"""Shared bake helpers: material -> emission rewiring, image saving."""
import bpy
from exp_common import *


# ------------------------------------------------------------ shader -> emission helpers
def _val(nt, node, what):
    """Output socket that carries `what` ('Base Color'|'Roughness'|'Metallic') of the shader node."""
    if node.type == 'BSDF_PRINCIPLED':
        inp = node.inputs[what]
        if inp.is_linked:
            return inp.links[0].from_socket
        c = nt.nodes.new('ShaderNodeRGB')
        dv = inp.default_value
        c.outputs[0].default_value = tuple(dv) if what == 'Base Color' else (float(dv),) * 3 + (1.0,)
        return c.outputs[0]
    if node.type == 'MIX_SHADER':
        fac = node.inputs[0]
        a_ = _val(nt, node.inputs[1].links[0].from_node, what)
        b_ = _val(nt, node.inputs[2].links[0].from_node, what)
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
        if fac.is_linked:
            nt.links.new(fac.links[0].from_socket, mx.inputs[0])
        else:
            mx.inputs[0].default_value = fac.default_value
        nt.links.new(a_, mx.inputs[6]); nt.links.new(b_, mx.inputs[7])
        return mx.outputs[2]
    raise RuntimeError('shader node %s' % node.type)


def emit_mat(mat, what):
    """Rewire the material output to an Emission of `what`; returns an undo function."""
    nt = mat.node_tree
    out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output][0]
    lk = out.inputs['Surface'].links[0]
    orig = lk.from_socket
    sock = _val(nt, lk.from_node, what)
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(sock, em.inputs['Color'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])

    def undo():
        nt.links.new(orig, out.inputs['Surface'])
    return undo



def save_color(img, path):
    save_image(img, path, standard=True)


def save_raw(img, path):
    img.file_format = 'PNG'
    img.filepath_raw = path
    img.save()


