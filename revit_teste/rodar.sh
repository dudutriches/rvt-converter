#!/bin/bash
# Uso: [REVIT=2023] bash revit_teste/rodar.sh <arquivo ou pasta> ...
#   -> abre cada .rfa/.rvt num Revit (2024 se REVIT nao for dado) em segundo plano
cd "$(dirname "$0")/.."
export CONVERSOR_TESTE="$(cygpath -w "$PWD/revit_teste")"
VER="${REVIT:-2024}"
: > revit_teste/lista.txt
for a in "$@"; do
  if [ -d "$a" ]; then find "$a" -maxdepth 1 \( -iname '*.rfa' -o -iname '*.rvt' \) | sort; else echo "$a"; fi
done | while read -r f; do cygpath -w "$(realpath "$f")"; done > revit_teste/lista.txt
rm -f revit_teste/resultado.json
powershell.exe -NoProfile -Command "pyrevit run '$(cygpath -w "$PWD/revit_teste/abrir_no_revit.py")' --revit=$VER | Out-Null"
PYTHONIOENCODING=utf-8 python - <<'PY'
import json, os
for r in json.load(open("revit_teste/resultado.json", encoding="utf-8")):
    extra = "" if not r["abriu"] else "%s elementos, %s tipos, versao %s, etiquetas %s (vazias %s)" % (r.get("elementos"), r.get("tipos"), r.get("versao"), r.get("etiquetas"), r.get("etiquetas_vazias"))
    print("%-6s %-60s %s" % ("ABRIU" if r["abriu"] else "FALHOU", os.path.basename(r["arquivo"])[:60],
                             extra if r["abriu"] else r["erro"].split("opened: ")[-1][:110].replace("\r\n", " ")))
PY
