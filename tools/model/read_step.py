"""Read a STEP assembly: every body with the names on its way down the assembly tree, placed
where it stands in the assembly. Bodies with no geometry are left out: a CAD program exports
a hidden or replaced body as an empty one under its old name."""
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDF import TDF_Label, TDF_LabelSequence
from OCP.TDocStd import TDocStd_Document
from OCP.TopLoc import TopLoc_Location
from OCP.XCAFDoc import XCAFDoc_DocumentTool


def _name(label):
    n = TDataStd_Name()
    return n.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), n) else ""


def leaves(path):
    """[(names from the root down, shape in assembly coordinates)] for every leaf of the file."""
    doc = TDocStd_Document(TCollection_ExtendedString("zi"))
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    if reader.ReadFile(path) != 1:
        raise SystemExit("cannot read %s as a STEP file" % path)
    reader.Transfer(doc)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    out = []

    def walk(label, place, names):
        name, target = _name(label), TDF_Label()
        if tool.IsReference_s(label) and tool.GetReferredShape_s(label, target):
            return walk(target, place.Multiplied(tool.GetLocation_s(label)), names + [name or _name(target)])
        if name and (not names or names[-1] != name):
            names = names + [name]
        if tool.IsAssembly_s(label):
            kids = TDF_LabelSequence()
            tool.GetComponents_s(label, kids)
            for i in range(1, kids.Length() + 1):
                walk(kids.Value(i), place, names)
            return
        shape, box = tool.GetShape_s(label).Moved(place), Bnd_Box()
        BRepBndLib.Add_s(shape, box)
        if not box.IsVoid():
            out.append((names, shape))

    roots = TDF_LabelSequence()
    tool.GetFreeShapes(roots)
    for i in range(1, roots.Length() + 1):
        walk(roots.Value(i), TopLoc_Location(), [])
    return out
