# -*- coding: utf-8 -*-
"""Roda DENTRO do Revit (pyrevit run). Recarrega uma familia (.rfa) num projeto, sobrescrevendo, e anota as
falhas da regeneracao das instancias. Lista: revit_teste/recarregar.txt, linhas "projeto|familia.rfa".
Resultado: revit_teste/recarregar_resultado.json."""
import io, json, os

AQUI = os.environ.get("CONVERSOR_TESTE")   # pasta revit_teste (o pyrevit run copia o script para outro lugar)
if not AQUI:
    raise SystemExit(u"Defina CONVERSOR_TESTE com o caminho da pasta revit_teste (o rodar.sh já faz isso).")
app = __revit__.Application
import clr
from Autodesk.Revit.DB import (Transaction, IFailuresPreprocessor, FailureProcessingResult, FailureSeverity,
                               IFamilyLoadOptions, Family, FilteredElementCollector, FamilyInstance)


class Coletor(IFailuresPreprocessor):
    def __init__(self, lista):
        self.lista = lista

    def PreprocessFailures(self, fa):
        for m in fa.GetFailureMessages():
            self.lista.append(u"%s: %s (%d elementos)" % (m.GetSeverity(), m.GetDescriptionText(), m.GetFailingElementIds().Count))
            if m.GetSeverity() == FailureSeverity.Warning:
                fa.DeleteWarning(m)
        return FailureProcessingResult.Continue


class Sobrescreve(IFamilyLoadOptions):
    def OnFamilyFound(self, familyInUse, overwriteParameterValues):
        overwriteParameterValues.Value = True
        return True

    def OnSharedFamilyFound(self, sharedFamily, familyInUse, source, overwriteParameterValues):
        overwriteParameterValues.Value = True
        return True


with open(os.path.join(AQUI, "recarregar.txt"), "rb") as f:
    pedidos = [l.strip().split(u"|") for l in f.read().decode("utf-8").splitlines() if l.strip()]
res = []
for proj, rfa in pedidos:
    r = {"projeto": proj, "familia": rfa, "revit": app.VersionNumber, "falhas": []}
    try:
        doc = app.OpenDocumentFile(proj)
        nome = os.path.splitext(os.path.basename(rfa))[0]
        conta = lambda: sum(1 for i in FilteredElementCollector(doc).OfClass(FamilyInstance) if i.Symbol.Family.Name == nome)
        r["instancias_antes"] = conta()
        tx = Transaction(doc, "recarregar")
        o = tx.GetFailureHandlingOptions(); o.SetFailuresPreprocessor(Coletor(r["falhas"])); tx.SetFailureHandlingOptions(o)
        tx.Start()
        fam = clr.Reference[Family]()
        r["carregou"] = doc.LoadFamily(rfa, Sobrescreve(), fam)
        r["commit"] = str(tx.Commit())
        r["instancias_depois"] = conta()
        doc.Close(False)
    except Exception as e:
        r["erro"] = u"%s: %s" % (type(e).__name__, e)
    res.append(r)
with io.open(os.path.join(AQUI, "recarregar_resultado.json"), "w", encoding="utf-8") as f:
    f.write(unicode(json.dumps(res, ensure_ascii=False, indent=1)))
