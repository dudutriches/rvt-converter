# -*- coding: utf-8 -*-
"""Leitor generico dos objetos do Revit, guiado pelo catalogo de classes (esquema.py)."""
import struct

TAM = {0x01: 1, 0x02: 1, 0x03: 2, 0x04: 4, 0x05: 4, 0x06: 4, 0x07: 8, 0x09: 16, 0x0a: 2, 0x0b: 8}
_TAM_GET = TAM.get


class Erro(Exception):
    pass


# Rastro (posicao, caminho do campo) de cada campo lido/gravado: so para depuracao (scripts de estudo ligam com
# objeto.RASTRO = True). Desligado, a conversao fica bem mais rapida.
RASTRO = False


# ---- armazenamento extensivel (Extensible Storage)
# O conteudo de um ESEntity.m_blob nao segue o catalogo: segue o esquema (ESSchema) guardado no proprio
# documento. Ele entra na fila de objetos como qualquer ponteiro. ES_ESQUEMAS = {guid: [(tipo, recipiente)]}
# em ordem de m_entryIndex; o conversor preenche antes de ler os elementos.
ES_ESQUEMAS = {}
ES_TAM = {"int": 4, "unsigned int": 4, "short": 2, "unsigned short": 2, "float": 4, "double": 8, "bool": 1,
          "char": 1, "unsigned char": 1, "GUIDvalue": 16, "XYZ": 24, "UV": 16}
ES_TEXTO = {"TCHAR", "AStringWrapper", "AString"}
ES_ID = {"ElementId"}


def nao_gravado(t):
    """Campo listado no catalogo mas que nao vai para o arquivo. A partir do 2027 o catalogo traz tambem os
    campos transitorios, marcados com o bit 0x02 no terceiro byte do tipo (ex.: DBView.m_horzDirTemp 0x21007,
    ElemRec.m_pElement 0x22010e, ADocument.m_massingDispType 0x120004)."""
    return bool((t[0] >> 16) & 0x02)


def _divide_par(s):
    """'A, B' -> ('A', 'B'), respeitando < > aninhados."""
    nivel = 0
    for i, ch in enumerate(s):
        if ch == "<":
            nivel += 1
        elif ch == ">":
            nivel -= 1
        elif ch == "," and nivel == 0:
            return s[:i].strip(), s[i + 1:].strip()
    raise Erro("tipo de par do armazenamento extensivel nao entendido: %r" % s)


def _acha(no, num, out):
    if isinstance(no, tuple):
        if len(no) == 3 and no[0] == "obj":
            if no[1] == num:
                out.append(no)
            for _, v in no[2]:
                _acha(v, num, out)
        else:
            for v in no:
                _acha(v, num, out)
    elif isinstance(no, list):
        for v in no:
            _acha(v, num, out)


def esquemas_es(esq, arvore):
    """{guid: [(tipo, recipiente)]} dos ESSchema encontrados numa arvore lida (ex.: Global/Latest)."""
    if "ESSchema" not in esq.por_nome:
        return {}
    achados = []
    _acha(arvore, esq.por_nome["ESSchema"].num, achados)
    res = {}
    for sch in achados:
        c = dict(sch[2])
        g = []
        _acha(c["m_guid"], esq.por_nome["GUIDvalue"].num, g)
        guid = dict(g[0][2])["m_guid"] if g else None
        campos = []
        for fl in c["m_fields"][1]:
            d = dict(fl[2])
            campos.append((inteiro_de(d["m_entryIndex"]), d["m_fieldTypeName"][1].decode("utf-16-le"),
                           inteiro_de(d["m_containerType"])))
        if guid:
            res[guid] = [(t, r) for _, t, r in sorted(campos)]
    return res


class Leitor(object):
    def __init__(self, esq, x, adiado=False):
        self.e = esq          # esquema.Leitor ja lido
        self.x = x
        self.p = 0
        self.adiado = adiado
        self.fila = []
        self.vistos = {1}
        self.rastro = [] if RASTRO else None
        # campos gravados de cada classe, guardados no proprio catalogo (vale para todos os leitores dele)
        self.lidos = esq.__dict__.setdefault("_campos_lidos", {})
        self.es = False
        self.cauda = b""
        self.es_esq = ES_ESQUEMAS

    def u16(self):
        v = struct.unpack_from("<H", self.x, self.p)[0]; self.p += 2; return v

    def u32(self):
        v = struct.unpack_from("<I", self.x, self.p)[0]; self.p += 4; return v

    def conta(self, onde):
        n = self.u32()
        if n > len(self.x) - self.p:
            raise Erro("quantidade %d absurda em %s (pos %d)" % (n, onde, self.p - 4))
        return n

    # ---- valores
    def simples(self, k, onde):
        if k == 0x08:
            n = self.conta(onde)
            s = self.x[self.p:self.p + 2 * n]; self.p += 2 * n
            if len(s) != 2 * n:
                raise Erro("texto cortado em %s" % onde)
            return ("s", s)
        if k not in TAM:
            raise Erro("tipo simples %02x em %s (pos %d)" % (k, onde, self.p))
        v = self.x[self.p:self.p + TAM[k]]; self.p += TAM[k]
        if len(v) != TAM[k]:
            raise Erro("fim dos dados em %s" % onde)
        return v

    def um(self, t, onde):
        """Um item do tipo t, sem considerar os indicadores de vetor."""
        cod = t[0]; k = cod & 0xff; f = (cod >> 8) & 0xff
        if k == 0x0d:
            nm, interno = t[-1]
            return self.valor(interno, onde + "/" + nm)
        if k == 0x0e:
            sub = f & 0x0f
            if sub == 0:
                return self.objeto(t[-1], onde)
            if sub == 3:
                return ("ref", self.u32())
            return self.ponteiro(onde)
        return self.simples(k, onde)

    def valor(self, t, onde):
        cod = t[0]
        if not cod & 0x5000:
            # atalho do caso mais comum: valor simples de tamanho fixo (mesmo resultado de um -> simples)
            n = _TAM_GET(cod & 0xff)
            if n is not None:
                p = self.p
                v = self.x[p:p + n]
                if len(v) != n:
                    raise Erro("fim dos dados em %s" % onde)
                self.p = p + n
                return v
        f = (cod >> 8) & 0xff
        if (f & 0x50) == 0x10:
            return ("fixo", [self.um(t, onde) for _ in range(t[1])])
        if f & 0x40 and (cod & 0xff) != 0x08:
            n = self.conta(onde)
            oi = onde + "[]"
            return ("vet", [self.um(t, oi) for _ in range(n)])
        return self.um(t, onde)

    def ponteiro(self, onde):
        """Ponteiro: 0 = nulo; ffffffff = objeto novo sem numero; n = objeto numero n
        (na primeira vez vem seguido da classe; depois e so a referencia)."""
        m = self.u32()
        if m == 0:
            return ("nulo",)
        if m != 0xffffffff:
            if m in self.vistos:
                return ("ja", m)
            self.vistos.add(m)
        num = self.u16()
        # O GUID do esquema pode comecar com 2 bytes que coincidem com um numero de classe valido
        # (ex.: c7fa1118-... comeca com 0x1118 = 4376). Por isso o GUID conhecido e conferido primeiro.
        guid_conhecido = (m == 0xffffffff and onde.endswith(".m_blob") and self.adiado
                          and self.x[self.p - 2:self.p + 14] in self.es_esq)
        if guid_conhecido or (num not in self.e.classes and m == 0xffffffff and onde.endswith(".m_blob")):
            # armazenamento extensivel: no lugar da classe vem o GUID do esquema (16 bytes);
            # o conteudo fica no fim do registro e e copiado como esta
            self.p -= 2
            g = self.x[self.p:self.p + 16]; self.p += 16
            if g in self.es_esq and self.adiado:
                alvo = ["es", g, None]           # conteudo vem na fila, lido pelo esquema
                self.fila.append((alvo, onde))
                return alvo
            self.es = True                       # esquema desconhecido: conteudo no fim do registro
            return ("es", g)
        if num not in self.e.classes:
            raise Erro("ponteiro %x para classe %d inexistente em %s (pos %d)" % (m, num, onde, self.p - 2))
        if self.adiado:
            alvo = ["novo", m, num, None]
            self.fila.append((alvo, onde))
            return alvo
        return ["novo", m, num, self.objeto(num, onde)]

    def objeto(self, num, onde):
        c = self.e.classes.get(num)
        if c is None:
            raise Erro("classe %d inexistente em %s" % (num, onde))
        campos = []
        if c.base:
            campos.append(("<base>", self.objeto(c.base, onde)))
        lidos = self.lidos.get(num)
        if lidos is None:
            lidos = self.lidos[num] = [(nm, t, "." + nm) for nm, t in c.campos if not nao_gravado(t)]
        rastro = self.rastro
        for nm, t, ponto in lidos:
            o = onde + ponto
            if rastro is not None:
                rastro.append((self.p, o))
            campos.append((nm, self.valor(t, o)))
        return ("obj", num, campos)

    def corpo_es(self, guid, onde):
        """Conteudo de um ESEntity pelo esquema: lista de pedacos ("b", bytes) e ("id", 8 ou 4 bytes)."""
        pedacos = []
        ident = self.e.por_nome.get("Identifier")
        largura_id = 8 if ident is not None and "m_id64" in dict(ident.campos) else 4

        def um(tipo):
            tipo = tipo.strip()
            if tipo.startswith("std::pair<") and tipo.endswith(">"):
                # item de mapa: chave e valor em sequencia (ex.: "std::pair< GUIDvalue, AString >")
                chave, val = _divide_par(tipo[len("std::pair<"):-1])
                um(chave); um(val)
            elif tipo in ES_TAM:
                n = ES_TAM[tipo]
                pedacos.append(("b", self.x[self.p:self.p + n])); self.p += n
            elif tipo in ES_TEXTO:
                n = self.conta(onde + "<es texto>")
                pedacos.append(("b", self.x[self.p - 4:self.p + 2 * n])); self.p += 2 * n
            elif tipo in ES_ID:
                pedacos.append(("id", self.x[self.p:self.p + largura_id])); self.p += largura_id
            else:
                raise Erro("armazenamento extensivel: tipo de campo %r ainda nao suportado em %s" % (tipo, onde))

        for tipo, recip in self.es_esq[guid]:
            if recip == 0:
                um(tipo)
            elif recip in (1, 2):
                # 1 = lista, 2 = mapa: u32 n + n itens (no mapa cada item e um std::pair chave/valor)
                n = self.conta(onde + "<es lista>")
                pedacos.append(("b", self.x[self.p - 4:self.p]))
                for _ in range(n):
                    um(tipo)
            else:
                raise Erro("armazenamento extensivel: recipiente %d ainda nao suportado em %s" % (recip, onde))
        if self.p > len(self.x):
            raise Erro("armazenamento extensivel passou do fim em %s" % onde)
        return pedacos

    def raiz(self):
        num = self.u16()
        r = self.objeto(num, self.e.classes[num].nome)
        while self.fila:
            alvo, onde = self.fila.pop(0)
            if alvo[0] == "es":
                alvo[2] = self.corpo_es(alvo[1], onde + "->")
                continue
            alvo[3] = self.objeto(alvo[2], onde + "->")
        if self.es:
            self.cauda = self.x[self.p:]; self.p = len(self.x)
        return ("raiz", num, r)


def inteiro_de(v):
    """Inteiro com sinal de um campo simples de 4 ou 8 bytes."""
    return struct.unpack("<q" if len(v) == 8 else "<i", v)[0]
