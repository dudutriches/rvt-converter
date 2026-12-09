# -*- coding: utf-8 -*-
"""Roda DENTRO do Revit (pyrevit run). Salva como .rfa familias carregadas num projeto.

Lista: revit_teste/extrair.txt, linhas "caminho_do_projeto|nome da familia|pasta_saida".
Resultado: revit_teste/extrair_resultado.json.
"""
import io, json, os

AQUI = os.environ.get("CONVERSOR_TESTE")   # pasta revit_teste (o pyrevit run copia o script para outro lugar)
if not AQUI:
    raise SystemExit(u"Defina CONVERSOR_TESTE com o caminho da pasta revit_teste (o rodar.sh já faz isso).")
app = __revit__.Application
from Autodesk.Revit.DB import FilteredElementCollector, Family, SaveAsOptions

with open(os.path.join(AQUI, "extrair.txt"), "rb") as f:
    pedidos = [l.strip().split(u"|") for l in f.read().decode("utf-8").splitlines() if l.strip()]
res = []
por_proj = {}
for proj, fam, saida in pedidos:
    por_proj.setdefault(proj, []).append((fam, saida))
for proj, fams in por_proj.items():
    doc = app.OpenDocumentFile(proj)
    try:
        todas = dict((f.Name, f) for f in FilteredElementCollector(doc).OfClass(Family))
        for fam, saida in fams:
            r = {"projeto": proj, "familia": fam}
            try:
                fd = doc.EditFamily(todas[fam])
                o = SaveAsOptions(); o.OverwriteExistingFile = True
                destino = os.path.join(saida, fam + ".rfa")
                fd.SaveAs(destino, o); fd.Close(False)
                r["salvo"] = destino
            except Exception as e:
                r["erro"] = u"%s: %s" % (type(e).__name__, e)
            res.append(r)
    finally:
        doc.Close(False)
with io.open(os.path.join(AQUI, "extrair_resultado.json"), "w", encoding="utf-8") as f:
    f.write(unicode(json.dumps(res, ensure_ascii=False, indent=1)))
