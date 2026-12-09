# -*- coding: utf-8 -*-
"""Roda DENTRO do Revit (pyrevit run). Grava revit_teste/api_<versao>.json com categorias, especificacoes, unidades,
simbolos, grupos e parametros internos que esta versao conhece."""
import io, json, os
from System import Enum
import Autodesk.Revit.DB as DB
app = __revit__.Application
ver = app.VersionNumber
res = {"versao": ver}
res["categorias"] = dict((str(n), int(v)) for n, v in zip(Enum.GetNames(DB.BuiltInCategory), Enum.GetValues(DB.BuiltInCategory)))
res["parametros"] = dict((str(n), int(v)) for n, v in zip(Enum.GetNames(DB.BuiltInParameter), Enum.GetValues(DB.BuiltInParameter)))
res["specs"] = sorted(t.TypeId for t in DB.UnitUtils.GetAllMeasurableSpecs())
try:
    res["specs_disciplina"] = sorted(t.TypeId for t in DB.SpecUtils.GetAllSpecs())
except Exception as e:
    res["specs_disciplina"] = str(e)
res["unidades"] = sorted(t.TypeId for t in DB.UnitUtils.GetAllUnits())
simb = set()
for u in DB.UnitUtils.GetAllUnits():
    try:
        for s in DB.FormatOptions.GetValidSymbols(u):
            if s.TypeId: simb.add(s.TypeId)
    except Exception:
        pass
res["simbolos"] = sorted(simb)
try:
    res["grupos"] = sorted(t.TypeId for t in DB.ParameterUtils.GetAllBuiltInGroups())
except Exception as e:
    res["grupos"] = str(e)
pid = {}
try:
    for t in DB.ParameterUtils.GetAllBuiltInParameters():
        try: pid[t.TypeId] = int(DB.ParameterUtils.GetBuiltInParameter(t))
        except Exception: pass
except Exception as e:
    pid = str(e)
res["parametros_forge"] = pid
AQUI = os.environ.get("CONVERSOR_TESTE")   # pasta revit_teste (o pyrevit run copia o script para outro lugar)
if not AQUI:
    raise SystemExit(u"Defina CONVERSOR_TESTE com o caminho da pasta revit_teste (o rodar.sh já faz isso).")
caminho = os.path.join(AQUI, "api_%s.json" % ver)
with io.open(caminho, "w", encoding="utf-8") as f:
    f.write(unicode(json.dumps(res, ensure_ascii=False, indent=0)))
