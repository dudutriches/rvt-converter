# -*- coding: utf-8 -*-
"""Roda DENTRO do Revit (pyrevit run). Para cada familia (.rfa) de revit_teste/lista.txt, despeja as tabelas de
consulta (FamilySizeTable) e os parametros/formulas. Resultado: revit_teste/tabelas_resultado.json."""
import io, json, os

AQUI = os.environ.get("CONVERSOR_TESTE")   # pasta revit_teste (o pyrevit run copia o script para outro lugar)
if not AQUI:
    raise SystemExit(u"Defina CONVERSOR_TESTE com o caminho da pasta revit_teste (o rodar.sh já faz isso).")
app = __revit__.Application
from Autodesk.Revit.DB import FamilySizeTableManager

with open(os.path.join(AQUI, "lista.txt"), "rb") as f:
    caminhos = [l.strip() for l in f.read().decode("utf-8").splitlines() if l.strip()]
res = []
for c in caminhos:
    r = {"arquivo": c, "revit": app.VersionNumber}
    try:
        doc = app.OpenDocumentFile(c)
        try:
            m = FamilySizeTableManager.GetFamilySizeTableManager(doc, doc.OwnerFamily.Id)
            tabs = {}
            if m is not None:
                for nome in m.GetAllSizeTableNames():
                    t = m.GetSizeTable(nome)
                    linhas = []
                    for i in range(t.NumberOfRows):
                        linhas.append([t.AsValueString(i, j) for j in range(t.NumberOfColumns)])
                    tabs[nome] = linhas
            r["tabelas"] = tabs
            fm = doc.FamilyManager
            pars = {}
            for p in fm.Parameters:
                v = None
                try:
                    v = fm.CurrentType.AsValueString(p)
                except Exception:
                    pass
                pars[p.Definition.Name] = [p.Formula, v]
            r["parametros"] = pars
        finally:
            doc.Close(False)
    except Exception as e:
        r["erro"] = u"%s: %s" % (type(e).__name__, e)
    res.append(r)
with io.open(os.path.join(AQUI, "tabelas_resultado.json"), "w", encoding="utf-8") as f:
    f.write(unicode(json.dumps(res, ensure_ascii=False, indent=1)))
