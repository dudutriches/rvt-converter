# -*- coding: utf-8 -*-
"""Compara dois .rfa pelo conteudo descompactado (ignora diferencas de compactacao).

Uso:  python comparar.py <meu.rfa> <referencia.rfa>
"""
import io, os, struct, sys
import rfa_io, esquema, particao
from conversor import gz1


def comparar(meu, ref):
    A = rfa_io.ler_streams(meu); B = rfa_io.ler_streams(ref)
    ok = True
    for arq in (meu, ref):
        tot = [rfa_io.conferir_codigos(v) for k, v in rfa_io.ler_streams(arq, bruto=True).items() if rfa_io.tem_codigo(k)]
        print("codigos de verificacao em %s: %d blocos, %d errados" % (os.path.basename(arq), sum(a for a, b in tot), sum(b for a, b in tot)))
    print("streams: meu %d, referencia %d, nomes iguais: %s" % (len(A), len(B), sorted(A) == sorted(B)))
    E = esquema.ler(gz1(B["Formats/Latest"])[1])
    for n in sorted(B):
        if n not in A:
            print("  FALTA %s" % n); ok = False; continue
        a, b = A[n], B[n]
        if n.startswith("Partitions/"):
            ia, ra = particao.ler(a, E); ib, rb = particao.ler(b, E)
            # a assinatura sai neutra de proposito (conversor.assinatura_neutra): nao conta como diferenca
            ma = [(i.nome, i.campos[:2] + i.campos[3:] if hasattr(i, "campos") else _marc(i)) if i.tipo == "marcador"
                  else ("bloco", i.classe, i.dados) for i in ia]
            mb = [(i.nome, i.campos[:2] + i.campos[3:] if hasattr(i, "campos") else _marc(i)) if i.tipo == "marcador"
                  else ("bloco", i.classe, i.dados) for i in ib]
            igual = ma == mb and a[:8] == b[:8]
            det = "itens %d x %d" % (len(ia), len(ib))
            if not igual:
                for k, (x, y) in enumerate(zip(ma, mb)):
                    if x != y:
                        det += " | primeiro item diferente: %d (%s x %s)" % (k, str(x)[:80], str(y)[:80]); break
        elif a.find(rfa_io.GZ_CAB[:4]) >= 0 and b.find(rfa_io.GZ_CAB[:4]) >= 0:
            pa, xa, sa = gz1(a); pb, xb, sb = gz1(b)
            igual = xa == xb and pa == pb
            # o sufixo e so enchimento (zeros + restos do Revit): mostra, mas nao conta como diferenca
            det = "descompactado %d x %d, prefixo igual: %s, sufixo %d x %d bytes" % (
                len(xa), len(xb), pa == pb, len(sa), len(sb))
        else:
            igual = a == b
            det = "%d x %d bytes" % (len(a), len(b))
            if not igual and len(a) == len(b):
                det += " | bytes diferentes: %s" % [i for i in range(len(a)) if a[i] != b[i]][:12]
        print("  %-32s %s  (%s)" % (n, "IGUAL" if igual else "DIFERENTE", det))
        ok = ok and igual
    return ok



def _marc(i):
    return "assinatura" if i.nome == "SignatureMarker" else i.bruto


if __name__ == "__main__":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    print("RESULTADO:", "conteudo identico ao da referencia" if comparar(sys.argv[1], sys.argv[2]) else "ha diferencas")
