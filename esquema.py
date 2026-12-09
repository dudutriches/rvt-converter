# -*- coding: utf-8 -*-
"""Leitor do catalogo de classes do Revit (stream Formats/Latest, ja descompactado)."""
import struct


SIMPLES = set(range(0x01, 0x0d))
FLAGS = {b | n for b in (0x00, 0x10, 0x50, 0x60) for n in range(8)}
OBJ_COM_REF = {0x00, 0x10, 0x50}


class Erro(Exception):
    pass


class Classe(object):
    __slots__ = ("nome", "num", "base", "ver", "campos", "fim", "pos")

    def __repr__(self):
        return "<%s #%s base=%s v%s %d campos>" % (self.nome, self.num, self.base, self.ver, len(self.campos))


class Leitor(object):
    def __init__(self, x):
        self.x = x
        self.p = 0
        self.classes = {}      # numero -> Classe
        self.por_nome = {}
        self.prox = 12         # numeracao: ordem de aparicao, comecando em 12
        self.tipos = {}        # codigo de tipo -> contagem

    def u16(self):
        v = struct.unpack_from("<H", self.x, self.p)[0]; self.p += 2; return v

    def u32(self):
        v = struct.unpack_from("<I", self.x, self.p)[0]; self.p += 4; return v

    def nome16(self):
        n = self.u16()
        if not 1 <= n <= 300:
            raise Erro("tamanho de nome de classe %d em %d" % (n, self.p - 2))
        s = self.x[self.p:self.p + n]; self.p += n
        return s.decode("latin-1")

    def classe(self):
        pre = self.u16()
        if pre != 0:
            raise Erro("preambulo %04x em %d" % (pre, self.p - 2))
        c = Classe(); c.pos = self.p
        c.nome = self.nome16()
        c.num = self.prox; self.prox += 1
        self.classes[c.num] = c; self.por_nome[c.nome] = c
        c.base = self.ref()
        c.ver = self.u32()
        nf = self.u32()
        if nf > 2000:
            raise Erro("%s: %d campos em %d" % (c.nome, nf, self.p - 4))
        c.campos = []
        for _ in range(nf):
            n = self.u32()
            if not 1 <= n <= 200:
                raise Erro("%s: nome de campo com %d em %d" % (c.nome, n, self.p - 4))
            nm = self.x[self.p:self.p + n].decode("latin-1"); self.p += n
            c.campos.append((nm, self.tipo(c.nome + "." + nm)))
        n = self.u32()
        if n > 100000:
            raise Erro("%s: %d GUIDs em %d" % (c.nome, n, self.p - 4))
        c.fim = self.x[self.p:self.p + 16 * n]; self.p += 16 * n   # lista de GUIDs (16 bytes cada)
        return c

    def ref(self):
        """Referencia de classe: 0 = nenhuma; 0x8000|n = definicao embutida a seguir."""
        t = self.u16()
        if t & 0x8000:
            c = self.classe()
            if c.num != (t & 0x7fff):
                raise Erro("numero %d esperado %d (%s) em %d" % (c.num, t & 0x7fff, c.nome, self.p))
            return c.num
        return t

    def tipo(self, onde):
        """Tipo de campo: (codigo, [quantidade], [classe | campo interno])."""
        cod = self.u32()
        k = cod & 0xff; f = (cod >> 8) & 0xff
        self.tipos[cod] = self.tipos.get(cod, 0) + 1
        if cod >> 16 > 0xff or k not in SIMPLES and k not in (0x0d, 0x0e) or f not in FLAGS:
            raise Erro("tipo %08x em %s (%d)" % (cod, onde, self.p - 4))
        t = [cod]
        if (f & 0x50) == 0x10:             # vetor de tamanho fixo
            t.append(self.u32())
        if k == 0x0d:                      # composto: um campo interno (nome, tipo)
            n = self.u32()
            if not 1 <= n <= 200:
                raise Erro("campo interno com %d em %s (%d)" % (n, onde, self.p - 4))
            nm = self.x[self.p:self.p + n].decode("latin-1"); self.p += n
            interno = self.tipo(onde + "/" + nm)
            t.append((nm, interno))
            if interno[0] & 0xff == 0x0e and (interno[0] >> 8) & 0x0f == 0:
                # composto de objetos repete a referencia da classe
                r = self.u16()
                if r != interno[-1]:
                    raise Erro("referencia repetida %d != %s em %s (%d)" % (r, interno[-1], onde, self.p - 2))
        elif k == 0x0e and (f & 0x0f) == 0:
            # vetor fixo de objetos traz uma referencia de classe por posicao
            t.append(self.ref())
        return tuple(t)

    def tudo(self):
        tops = []
        while self.p < len(self.x) and self.x[self.p:].strip(b"\x00"):
            tops.append(self.classe())
        return tops


def ler(x):
    L = Leitor(x)
    L.tudo()
    return L
