"""Blender 5.1. Build editable Bezier driven strips from annotated views."""
import bpy, sys, json, math, random
from pathlib import Path
from mathutils import Vector
from math import sin, cos, pi

def guides(cfg):
    scale = cfg['width']
    origin = Vector(cfg.get('origin',[0,0,0]))
    if scale <= 0:
        raise ValueError('Head width must be positive')
    for g in cfg['groups']:
        def trace(row):
            if 'front' not in cfg:
                return [origin + Vector(p)*scale for p in row]
            cx, eye, span = cfg['front']
            return [origin + Vector(((x-cx)/span, depth, (eye-z)/span))*scale
                    for x,z,depth in row]
        left = trace(g['path'])
        right = trace(g.get('edge',g['path']))
        count = g.get('count',1)
        if len(left)!=len(right) or len(left)<2 or not 1<=count<=128 or g['width']<=0:
            raise ValueError(g['name'])
        for i in range(count):
            t=i/max(1,count-1)
            path=[p.lerp(q,t) for p,q in zip(left,right)]
            for side in ([1,-1] if g.get('mirror') else [1]):
                pts=[Vector((origin.x+side*(p.x-origin.x),p.y,p.z)) for p in path]
                if any((p-q).length<1e-5*scale for p,q in zip(pts,pts[1:])):
                    raise ValueError('Coincident points: '+g['name'])
                n=Vector(g['normal'])
                n.x*=side
                if n.length<1e-6:
                    raise ValueError('Zero normal')
                yield g,pts,n.normalized(),side

def material(name, color):
    import numpy as np
    mat=bpy.data.materials.new(name)
    if bpy.app.version < (5,0,0):
        mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.235
    bs.inputs['Anisotropic'].default_value=.53
    def node(kind,x,y):
        o=nt.nodes.new('ShaderNode'+kind)
        o.location=(x,y)
        return o
    # Linear channels: fibre tone, coverage, roughness. Smooth longitudinal drift.
    n=1024
    rng=np.random.default_rng(37)
    x=(np.arange(n)[None,:]+.5)/n
    y=(np.arange(n)[:,None]+.5)/n
    u=x+.012*np.sin(6*y+7*x)+.005*np.sin(12*y+13*x)
    def band(freq):
        return np.interp(u,np.linspace(-.05,1.05,freq),rng.random(freq))
    broad,fine,thread=band(13),band(51),band(137)
    tone=np.clip(.27*broad+.55*fine+.18*thread,0,1)
    border=np.minimum(x,1-x)
    clip=lambda t:np.clip(t,0,1)
    fade=clip((border-.012)/.32)*clip((y+.01)/.155)*clip((1-y)/.19)
    density=clip((fade+.83*(fine-.52)+.48*(thread-.5)-.23)*3.6)
    density*=clip(border*65)*clip(y*80)*clip((1-y)*100)
    pixels=np.stack([tone,density,.58-.22*tone,np.ones_like(tone)],axis=-1)
    tex=bpy.data.images.new(name+'.Comb',width=n,height=n,alpha=False)
    tex.colorspace_settings.name='Non-Color'
    tex.pixels.foreach_set(pixels.astype('f').ravel())
    tex.update()
    tex.pack()
    image=node('TexImage',-990,140)
    image.image=tex
    image.extension='EXTEND'
    split=node('SeparateColor',-640,140)
    ramp=node('ValToRGB',-395,370)
    for e,w,k in zip(ramp.color_ramp.elements,[.20,.82],[.23,2.35]):
        e.position=w
        e.color=(*[min(1,c*k) for c in color],1)
    link=nt.links.new
    link(image.outputs[0],split.inputs[0])
    link(split.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],bs.inputs['Base Color'])
    link(split.outputs[1],bs.inputs['Alpha'])
    link(split.outputs[2],bs.inputs['Roughness'])
    tan=node('Tangent',-350,-370)
    tan.direction_type='UV_MAP'
    tan.uv_map='HairUV'
    link(tan.outputs[0],bs.inputs['Tangent'])
    bump=node('Bump',-350,-110)
    bump.inputs['Strength'].default_value=.32
    bump.inputs['Distance'].default_value=.000042
    link(split.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    mat.diffuse_color=(*color,1)
    return mat

def bundle(parent,mat,label,g,path,normal,side,width,rng):
    curve=bpy.data.curves.new(label,'CURVE')
    curve.dimensions='3D'
    curve.twist_mode='MINIMUM'
    # Tessellate the profile before deformation and sample the Bezier at
    # least twice as densely as the resulting rows, including tight turns.
    main_u=g.get('u_segments',g.get('columns',7)-1)
    sub=g.get('secondary_u',max(3,math.ceil(main_u*.55)))
    filament=g.get('fibre_u',1)
    steps=g.get('v_segments',math.ceil(g.get('steps',24)*g.get('v_scale',1.25)))
    if not all(type(n) is int and 1<=n<=32 for n in (main_u,sub,filament)) or not isinstance(steps,int) or not 4<=steps<=512:
        raise ValueError('U segments 1..32, V segments 4..512')
    curve.resolution_u=min(64,max(16,math.ceil(steps*2/(len(path)-1))))
    curve.use_stretch=True
    curve.use_deform_bounds=True
    sp=curve.splines.new('BEZIER')
    sp.bezier_points.add(len(path)-1)
    for bp,p in zip(sp.bezier_points,path):
        bp.co=p-path[0]
        bp.handle_left_type=bp.handle_right_type='AUTO'
    guide=bpy.data.objects.new(label,curve)
    parent.objects.link(guide)
    guide.location=path[0]
    guide.hide_render=True
    guide.show_in_front=True
    mesh=bpy.data.meshes.new(label+'.cards')
    card=bpy.data.objects.new(mesh.name,mesh)
    parent.objects.link(card)
    card.parent=guide
    mesh.materials.append(mat)
    layers=g.get('layers',4)
    if not 1<=layers<=5:
        raise ValueError(label)
    # Sample Blender's actual local Y/Z frame so a strip faces the requested view.
    length=sp.calc_length()
    def probe():
        mesh.from_pydata([(length*i/steps,y,z) for i in range(steps+1)
                          for y,z in [(0,0),(width,0),(0,width)]],[],[])
        mod=card.modifiers.new('Follow guide','CURVE')
        mod.object=guide
        mod.deform_axis='POS_X'
        bpy.context.view_layer.update()
        obj=card.evaluated_get(bpy.context.evaluated_depsgraph_get())
        coords=[v.co.copy() for v in obj.data.vertices]
        mesh.clear_geometry()
        return coords
    frame=probe()
    angles=[]
    for j in range(steps+1):
        p,y,z=frame[3*j:3*j+3]
        u,v=(y-p).normalized(),(z-p).normalized()
        # Width vector crossed with length must point outwards.
        a,b=normal.dot(v),-normal.dot(u)
        theta=math.atan2(b,a)
        if angles:
            theta=angles[-1]+(theta-angles[-1]+pi/2)%pi-pi/2
            if a*a+b*b<.03:
                theta=angles[-1]
        angles.append(theta)
    # Filter fast frame changes at tangencies, without changing the guide.
    for _ in range(3):
        angles=[angles[0]]+[(a+2*b+c)/4 for a,b,c in zip(angles,angles[1:],angles[2:])]+[angles[-1]]
    verts,faces,uv=[],[],[]
    fine=g.get('fibres',0)
    if not 0<=fine<=64:
        raise ValueError('fibres must be between 0 and 64')
    extra=random.Random(rng.getstate()[1][0]+sum(map(ord,label))+int(label.split('.')[-1])*997)
    for k,factor in enumerate([1,.6,.30,.14,.07][:layers]+[.024]*fine):
        hair=k>=layers
        rnd=extra if hair else rng
        phase=rnd.uniform(-pi,pi)
        off=0 if k==0 else rnd.uniform(-.63,.63)
        reach=rnd.uniform(.88,1) if k else 1
        roll=rnd.uniform(-.095,.095)
        power=rnd.uniform(2,4)
        columns=1+(filament if hair else (sub if k else main_u))
        drift=rnd.uniform(-.18,.18) if hair else .07
        height=rnd.uniform(.09,.30) if hair else k*.036
        for j in range(steps+1):
            t=j/steps
            r=width*.5*factor*(.012+(.68+.32*sin(min(1,t*4)*pi/2))*
                (1-t**power)**g.get('taper',.65))
            angle=angles[j]+roll+.055*sin(phase+t*5)+side*math.radians(g.get('twist',0))*t
            base=len(verts)
            for col in range(columns):
                x=2*col/(columns-1)-1
                across=x*r+width*(off+drift*sin(t*6+phase))*(.36+.64*sin(pi*t)**.65) if k else x*r
                lift=.095*r*(1-x*x)+width*height*(.12+.88*sin(t*pi))
                verts.append((length*t*reach,across*cos(angle)-lift*sin(angle),
                              across*sin(angle)+lift*cos(angle)))
                uv.append((.5+x*(.026 if hair else .5),t))
            if j:
                for i in range(base,base+columns-1):
                    faces.append((i-columns,i,i+1,i+1-columns))
    mesh.from_pydata(verts,[],faces)
    layer=mesh.uv_layers.new(name='HairUV')
    for loop in mesh.loops:
        layer.data[loop.index].uv=uv[loop.vertex_index]
    for face in mesh.polygons:
        face.use_smooth=True
    mesh.update()
    return card

def build(cfg):
    specs=list(guides(cfg))
    if not specs:
        raise ValueError('No guides')
    root=bpy.data.collections.new('HairCards')
    bpy.context.scene.collection.children.link(root)
    mat=material(root.name,cfg.get('color',[.024,.019,.017]))
    rng=random.Random(cfg.get('seed',534))
    groups={}
    cards=[]
    for i,(g,path,n,side) in enumerate(specs):
        defaults={k:cfg[k] for k in ('fibres','u_segments','secondary_u','fibre_u','v_segments','v_scale') if k in cfg}
        if 'columns' in g:
            defaults.pop('u_segments',None)
        g={**defaults,**g}
        label=g['name']
        if label not in groups:
            groups[label]=bpy.data.collections.new(label)
            root.children.link(groups[label])
        # Vary the free end, leaving roots and tie points registered.
        spread=g.get('jitter',0)*cfg['width']
        direction=(path[-1]-path[-2]).normalized()
        delta=direction*rng.uniform(-spread,spread)+direction.cross(n)*rng.uniform(-spread*.48,spread*.48)
        for j in range(1,len(path)):
            path[j]+=delta*(j/(len(path)-1))**3
        cards.append(bundle(groups[label],mat,f'Guide.{label}.{i:03}',g,path,n,side,
                            cfg['width']*g['width']*rng.uniform(.93,1.07),rng))
    bpy.context.view_layer.update()
    return cards

if __name__=='__main__':
    src,out=map(lambda p:Path(p).resolve(),sys.argv[sys.argv.index('--')+1:])
    if out.exists() or out.suffix!='.blend':
        raise ValueError('Choose a new .blend output')
    if not bpy.data.filepath:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    cards=build(json.loads(src.read_text(encoding='utf-8-sig')))
    print('Built guides:',len(cards))
    bpy.ops.wm.save_as_mainfile(filepath=str(out),copy=True,relative_remap=True)



