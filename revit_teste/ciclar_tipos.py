# -*- coding: utf-8 -*-
"""Roda DENTRO do Revit (pyrevit run). Abre cada familia de revit_teste/lista.txt, torna cada tipo o atual
(forca a regeneracao da geometria) e anota as falhas que o Revit acusa. Resultado: revit_teste/ciclar_resultado.json."""
import io, json, os

AQUI = os.environ.get("CONVERSOR_TESTE")   # pasta revit_teste (o pyrevit run copia o script para outro lugar)
if not AQUI:
    raise SystemExit(u"Defina CONVERSOR_TESTE com o caminho da pasta revit_teste (o rodar.sh já faz isso).")
app = __revit__.Application
from Autodesk.Revit.DB import (Transaction, IFailuresPreprocessor, FailureProcessingResult, FailureSeverity,
                               FilteredElementCollector, GenericForm)


class Coletor(IFailuresPreprocessor):
    def __init__(self, lista):
        self.lista = lista

    def PreprocessFailures(self, fa):
        for m in fa.GetFailureMessages():
            self.lista.append(u"%s: %s (%d elementos)" % (m.GetSeverity(), m.GetDescriptionText(), m.GetFailingElementIds().Count))
            if m.GetSeverity() == FailureSeverity.Warning:
                fa.DeleteWarning(m)
        return FailureProcessingResult.Continue


with open(os.path.join(AQUI, "lista.txt"), "rb") as f:
    caminhos = [l.strip() for l in f.read().decode("utf-8").splitlines() if l.strip()]
res = []
for c in caminhos:
    r = {"arquivo": c, "revit": app.VersionNumber, "falhas": []}
    try:
        doc = app.OpenDocumentFile(c)
        fm = doc.FamilyManager
        formas = lambda: sum(1 for g in FilteredElementCollector(doc).OfClass(GenericForm))
        r["formas_antes"] = formas()
        r["tipos"] = fm.Types.Size
        for t in list(fm.Types):
            tx = Transaction(doc, "ciclar")
            o = tx.GetFailureHandlingOptions(); o.SetFailuresPreprocessor(Coletor(r["falhas"]))
            tx.SetFailureHandlingOptions(o)
            tx.Start()
            try:
                fm.CurrentType = t
                doc.Regenerate()
                st = tx.Commit()
                r.setdefault("commits", []).append(u"%s: %s" % (t.Name, st))
            except Exception as e:
                r["falhas"].append(u"%s: %s" % (t.Name, e))
                if tx.HasStarted() and not tx.HasEnded():
                    tx.RollBack()
        r["formas_depois"] = formas()
        doc.Close(False)
    except Exception as e:
        r["erro"] = u"%s: %s" % (type(e).__name__, e)
    res.append(r)
    with io.open(os.path.join(AQUI, "ciclar_resultado.json"), "w", encoding="utf-8") as f:
        f.write(unicode(json.dumps(res, ensure_ascii=False, indent=1)))
