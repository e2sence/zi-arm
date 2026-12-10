"""Thin out a triangle mesh. Used for bought parts only (motors, boards): they carry most of
the triangles of the assembly and none of its meaning. Printed parts are never touched."""
import numpy as np
import fast_simplification
import trimesh

SHARP_DEGREES = 32          # edges sharper than this stay crisp after thinning


def slim(vertices, faces, keep):
    """vertices [(x, y, z)], faces [(a, b, c)], keep: the fraction of triangles to leave.
    Returns (vertices, faces) as numpy arrays, float32 and uint32."""
    mesh = trimesh.Trimesh(np.asarray(vertices, dtype=float), np.asarray(faces), process=False)
    mesh.merge_vertices(digits_vertex=3)
    v, f = fast_simplification.simplify(np.asarray(mesh.vertices, dtype=np.float32),
                                        np.asarray(mesh.faces, dtype=np.int32), target_reduction=1 - keep, agg=5)
    mesh = trimesh.Trimesh(v, f, process=False)
    mesh.remove_unreferenced_vertices()
    mesh = trimesh.graph.smooth_shade(mesh, angle=np.radians(SHARP_DEGREES))
    return np.asarray(mesh.vertices, dtype="<f4"), np.asarray(mesh.faces, dtype="<u4")
