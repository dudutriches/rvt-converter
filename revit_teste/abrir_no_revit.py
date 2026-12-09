# -*- coding: utf-8 -*-
"""Roda DENTRO do Revit (pyrevit run). Abre cada familia/projeto da lista e anota se abriu.

Lista: revit_teste/lista.txt (um caminho por linha). Resultado: revit_teste/resultado.json.
Uso:  pyrevit run revit_teste/abrir_no_revit.py --revit=2024
"""
import io, json, os, traceback, time

AQUI = os.environ.get("CONVERSOR_TESTE")   # pasta revit_teste (o pyrevit run copia o script para outro lugar)
if not AQUI:
    raise SystemExit(u"Defina CONVERSOR_TESTE com o caminho da pasta revit_teste (o rodar.sh já faz isso).")
app = __revit__.Application

from Autodesk.Revit.DB import (OpenOptions, ModelPathUtils, FilteredElementCollector, DetachFromCentralOption,
                               BasicFileInfo)

# le tudo de uma vez: o leitor de texto do IronPython quebra quando um acento (2 bytes) cai na divisa do bloco
with open(os.path.join(AQUI, "lista.txt"), "rb") as f:
    caminhos = [l.strip() for l in f.read().decode("utf-8").splitlines() if l.strip()]
res = []
for c in caminhos:
    r = {"arquivo": c, "revit": app.VersionNumber}
    t = time.time()
    try:
        try:
            r["versao"] = BasicFileInfo.Extract(c).Format
        except Exception as e:
            r["versao"] = "?"
        doc = app.OpenDocumentFile(c)
        r["abriu"] = True
        try:
            r["familia"] = doc.IsFamilyDocument
            r["elementos"] = FilteredElementCollector(doc).WhereElementIsNotElementType().GetElementCount()
            r["tipos"] = FilteredElementCollector(doc).WhereElementIsElementType().GetElementCount()
            cats = {}
            for e in FilteredElementCollector(doc).WhereElementIsNotElementType():
                try:
                    if e.Category is not None:
                        n = e.Category.Name
                        cats[n] = cats.get(n, 0) + 1
                except Exception:
                    pass
            r["categorias"] = cats
            # lista id/categoria/classe de cada elemento (para achar exatamente o que sumiu entre versoes)
            try:
                pasta_ids = os.path.join(AQUI, "ids"); os.path.isdir(pasta_ids) or os.makedirs(pasta_ids)
                with io.open(os.path.join(pasta_ids, "%s_%s.txt" % (os.path.basename(c), app.VersionNumber)), "w", encoding="utf-8") as fi:
                    for e in FilteredElementCollector(doc).WhereElementIsNotElementType():
                        try:
                            cn = e.Category.Name if e.Category is not None else u"-"
                        except Exception:
                            cn = u"?"
                        try:
                            ide = e.Id.Value             # 2024+ (no 2026+ IntegerValue nao existe mais)
                        except Exception:
                            ide = e.Id.IntegerValue
                        fi.write(u"%s\t%s\t%s\n" % (ide, cn, e.GetType().Name))
            except Exception as e:
                r["ids_erro"] = str(e)
            # etiquetas sem elemento etiquetado (o 2025+ guarda as referencias noutro lugar)
            try:
                from Autodesk.Revit.DB import IndependentTag
                tags = list(FilteredElementCollector(doc).OfClass(IndependentTag))
                r["etiquetas"] = len(tags)
                r["etiquetas_vazias"] = sum(1 for g in tags if g.GetTaggedReferences().Count == 0)
            except Exception as e:
                r["etiquetas_erro"] = str(e)
            # cargas dos quadros eletricos (o 2027 guarda as cargas por classificacao noutro formato)
            try:
                from Autodesk.Revit.DB import BuiltInCategory, BuiltInParameter
                cargas = {}
                for e in FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_ElectricalEquipment).WhereElementIsNotElementType():
                    for nome in ("RBS_ELEC_PANEL_TOTALLOAD_PARAM", "RBS_ELEC_PANEL_TOTALESTLOAD_PARAM",
                                 "RBS_ELEC_PANEL_TOTAL_CONNECTED_CURRENT_PARAM", "RBS_ELEC_PANEL_TOTAL_DEMAND_CURRENT_PARAM"):
                        try:
                            p = e.get_Parameter(getattr(BuiltInParameter, nome))
                            if p is not None and p.HasValue:
                                cargas[nome] = round(cargas.get(nome, 0.0) + p.AsDouble(), 3)
                        except Exception:
                            pass
                r["cargas"] = cargas
            except Exception as e:
                r["cargas_erro"] = str(e)
            r["vistas"] = sum(1 for v in FilteredElementCollector(doc).OfClass(__import__("Autodesk").Revit.DB.View))
        except Exception as e:
            r["contagem_erro"] = str(e)
        doc.Close(False)
    except Exception as e:
        r["abriu"] = False
        r["erro"] = u"%s: %s" % (type(e).__name__, e)
    r["segundos"] = round(time.time() - t, 1)
    res.append(r)
    with io.open(os.path.join(AQUI, "resultado.json"), "w", encoding="utf-8") as f:
        f.write(unicode(json.dumps(res, ensure_ascii=False, indent=1)))
