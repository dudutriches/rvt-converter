# Formato dos arquivos do Revit (.rfa) — o que já foi decifrado

Tudo aqui foi descoberto comparando arquivos salvos pelo Revit (originais 2024–2027 e versões 2023 de referência dos
mesmos arquivos, que não vão no repositório). Nenhum programa do Revit foi desmontado ou descompilado; nomes de
enums e categorias vêm da API pública (`revit_teste/dump_api.py`).
Nada vem de documentação: o que está marcado como "hipótese" ainda não foi provado.

## Camadas

1. **Contêiner OLE** (arquivo composto), setores de 4096 bytes. `rfa_io.ler_streams` / `gravar_streams`.
2. **Código de verificação**: em todo stream, a cada 65.249 bytes os últimos 353 são o resto da divisão dos
   64.896 bytes anteriores por `x^2805 + x^510 + 1` (bloco lido com o bit menos significativo primeiro, mais
   12 bits zero). `rfa_io.codigo`. Provado: recalcula 78 de 78 registros.
   - É um código de Hamming intercalado: `x^2805 + x^510 + 1 = h(x^255)`, `h = x^11 + x^2 + 1` (255 trilhas de
     2047 bits). Só existe nos streams `Contents`, `Formats/*`, `Global/*`, `Partitions/*`.
   - **O último bloco (parcial) também tem código** (era o "trailer de 32 bytes" que o PDF do rvtconvert não
     decifrou). Mesmo esquema com `h(x^d)`, h primitivo de grau m ∈ {4,5,6,7,9,11}; `d = max(65, piso(8T/(2^m-1)))`,
     T = bytes do bloco; m sai de T por faixas (`rfa_io.FAIXAS`). Se d > 65 a palavra ocupa os primeiros
     d·(2^m−1) bits (o Revit enche os dados com zeros até completar); se d = 65 a paridade termina no último bit.
     Entre o fim dos dados e a paridade o Revit deixa bits de lixo (cobertos pelo código, sem significado).
     Provado: 10.014 de 10.014 blocos finais em 604 arquivos (famílias e projetos) — mesmo T e código válido.
     Até 28/11/2026 o conversor copiava o rabo do 2024 e os 9 streams saíam com o último bloco inválido.
   - **Campo de 13 bits antes da paridade do último bloco** (no bloco cheio são 12 bits zero). Não é lixo:
     mesmo conteúdo → mesmo valor. Não é contador de enchimento nem CRC do bloco/stream (testado). Não
     decifrado, mas **o Revit não confere**: a referência com o campo zerado no `History` abriu (teste 09, 28/11).
   - **Regras do gravador que o Revit confere** (testes no Revit 2024, 28/11): bloco cheio só com **d ímpar**
     (1.663 de 1.663 casos; com d = 184 o `Global/Latest` deu "dados corrompidos"); bloco encurtado só com
     **≥ 63 bits** de folga até a palavra cheia (com 7 bits o `Contents` deu "dados corrompidos").
   - O `Formats/Latest` vai como `formats_2023_bruto.bin` (stream inteiro do `_R2023`, com códigos).
3. **gzip**: cabeçalho fixo `1f8b080000000000000b`, deflate, CRC32, tamanho. `rfa_io.gunzip_em` / `gzip_revit`.
4. **Objetos**: cada stream descompactado é `u16 número da classe` + os campos na ordem do catálogo.

## Catálogo de classes — `Formats/Latest` (`esquema.py`, lê 100% em 2023, 2024 e 2027)

- Classe: `u16 0`, `u16 tamanho`, nome, referência da classe-base, `u32 versão`, `u32 nº de campos`, campos,
  `u32 n` + n GUIDs de 16 bytes.
- Referência de classe: `u16`; 0 = nenhuma; com o bit `0x8000` a definição vem embutida logo depois.
- Número da classe = ordem de aparição no stream, começando em 12.
- Campo: `u32 tamanho`, nome, tipo. Tipo = `u32`: byte baixo = espécie, byte seguinte = indicadores.
  - Espécies: 01 bool (1), 02 byte (1), 03 short (2), 04 int (4), 05 uint (4), 06 float (4), 07 double (8),
    08 texto (`u32 n` + n caracteres UTF-16), 09 GUID (16), 0b int64 (8), 0d composto (um campo interno),
    0e objeto.
  - Indicadores: `0x10` vetor fixo (vem `u32 quantidade` no catálogo), `0x40` vetor variável (`u32 n` nos dados),
    `0x60` texto. Em objeto (0e) o nibble baixo: 0 = embutido (tem referência de classe), 1/2/4 = ponteiro dono,
    3 = referência de volta.
- O catálogo dos dois `_R2023` é idêntico byte a byte: dá para usar o da amostra como catálogo 2023 fixo.

## Objetos (`objeto.py`)

- Objeto embutido: campos da classe-base primeiro, depois os da classe.
- Ponteiro: `u32`. 0 = nulo; `ffffffff` = objeto novo sem número; outro valor = número do objeto
  (o documento é o 1; num registro de elemento o próprio elemento é o 2; numa família aninhada o documento
  dela é o 2). Na primeira vez que um número aparece, vem seguido de `u16 classe`. O corpo do objeto apontado
  NÃO vem ali: vai para uma fila e é gravado depois que o objeto atual termina (ordem de chegada).
- **Os números são sequenciais, na ordem da primeira menção** (o próprio objeto ou uma referência a ele que venha
  antes; em 10.833 de 10.850 registros é só 3, 4, 5…; nos outros 17 há referências adiantadas). O leitor do Revit
  numera na mesma ordem e não usa o número gravado: se um objeto numerado sai (campo ou classe sem equivalente) e
  os outros mantêm o número, dá "can't get loaded object with Tag=n" (CArchiveException 105) e o elemento some
  ("missing elem ... removed"). Ex.: `AnalyticalPanel.m_oPanelSurface` (2025+, número 5) — os 14 painéis
  analíticos do DynamoSample sumiam. `converte.Gravador.numera`/`w_ref` renumeram; referência a objeto que não vai
  para o destino vira nulo (segunda passada).
- Tipo 0a = número de classe (`u16`), usado no cabeçalho do elemento para dizer a classe dele.
- Armazenamento extensível (`ESEntity.m_blob`): depois de `ffffffff` vem o GUID do esquema (16 bytes) no lugar
  da classe; o conteúdo fica no fim do registro e é copiado como está.
- Todo stream termina com `u32 0`. `Global/History` tem depois do objeto um trecho extra (os episódios),
  copiado como está.
- Lê por inteiro, em 2023 e 2024, todos os streams e os 25 mil registros de elementos da caixa de gordura.
  O arquivo 2027 ainda falha (texto e ponteiro mudaram de formato).

## `Global/ContentDocuments` (famílias aninhadas)

Repetição de: `ContentMarker` (28 bytes) + `u32 tamanho` + `ADocument` (com a tabela de elementos dele dentro)
+ `u32 tamanho` de novo. Termina com um `ContentMarker` sozinho.

## `Partitions/0` (os elementos)

8 bytes de prefixo, depois, para cada documento (principal primeiro, depois as famílias aninhadas na mesma
ordem do `ContentDocuments`):

- `ContentMarker`: chave do documento (nula = principal) + quantidade de elementos.
- Para cada bloco: `SegmentMarker` (bits, nº de registros, tamanho do gzip + 8, soma dos tamanhos dos corpos),
  `u32 tipo` + `u32 0`, bloco gzip, `SegmentCheckback` (repete o tamanho).
- `SegmentMarker` zerado + `SignatureMarker`: `m_privateSignature` (64 bytes, diferentes em cada documento de cada
  arquivo) + `m_publicSignature` (o texto "Data generated by Autodesk® Revit®"). **O Revit 2024 não confere**:
  27 de 27 arquivos abriram iguais com a assinatura original, com os 64 bytes zerados e com zeros + outro texto,
  sem aviso no journal (08/12/2026). Como o arquivo convertido não foi gerado pelo Revit, o conversor zera os
  64 bytes e grava "Data converted by an open-source converter (not by Revit)" (`conversor.assinatura_neutra`).

No fim, um `ContentMarker` com quantidade -1 e um resto de bytes copiado como está.

Tipos de bloco: 101 = cabeçalho de cada elemento (`ElementHeader`), 102 = corpo do elemento, 103 = geometria
gerada (GRep). Registro: `id` (4 bytes no 2023, 8 do 2024 em diante), nos tipos 102/103 `u32 Adler-32 do corpo`,
`u32 tamanho`, corpo (`u16 classe` + objeto), `u32 tamanho` de novo.

Bloco descompactado tem no máximo 131.072 bytes. Registro que não cabe no bloco atual começa um bloco novo.
Registro maior que o limite é partido: bits 6 = começo (cabeçalho + 131.072 bytes do corpo), 7 = meio,
5 = fim (resto do corpo + tamanho). Bits 4 = bloco só de registros inteiros.

## Regras da conversão 2024 → 2023 (`regras.py`)

Tudo o mais sai sozinho do catálogo (campo que existe nos dois lados é copiado pelo nome; id de 64 bits vira
32; campo só do 2024 é descartado; campo só do 2023 recebe zero). As exceções aprendidas:

- Campos renomeados: `m_id64` → `m_id`, `m_other64` → `m_other`, `TreeItemData`, grupo de parâmetro.
- Grupo de parâmetro: texto no 2024 (`autodesk.parameter.group:...`), id interno no 2023. Tabela com os 11
  grupos vistos; grupo desconhecido vira -1 e é avisado.
- Categorias que só existem do 2024 em diante: saem das listas e levam junto o estilo gráfico (`GStyleElem`).
- Lista de elementos únicos: o 2023 conhece 85; o que passa disso sai, com o elemento.
- Elemento cuja classe não existe no 2023 (`DrawOrder3dElem`) sai inteiro, dos três tipos de bloco, da
  tabela de elementos e das listas de pais e de índices.
- `DrawOrderMgr3dFamily` é gravado como `DrawOrderMgr`.
- Filtros de desenho das vistas: a posição vazia vira um `MassingDrawFilter`.
- `ViewDisplayModel.m_bShowSurfacePatterns` nasce verdadeiro.
- Total de elementos (principal + aninhadas) regravado na tabela de incrementos.
- Texto do build e do histórico; cabeçalho de `Contents` e da miniatura.

## Como usar

```
python conversor.py "entrada.rfa" "saida.rfa"
python comparar.py "saida.rfa" "referencia_R2023.rfa"
python lote.py lista.txt|pasta "pasta_saida" [processos]   # converte e rele cada resultado com o catalogo 2023
bash revit_teste/rodar.sh <arquivos ou pastas>              # abre cada .rfa num Revit 2024 em segundo plano
```

`revit_teste/rodar.sh` usa `pyrevit run` (instância própria do Revit 2024, sem tela, ~30 s + ~1 s por família) e
`abrir_no_revit.py` (`OpenDocumentFile` em cada arquivo). Validado contra os testes manuais: mesmos resultados e
mesmas mensagens ("Dicionários de dados inválidos" = CArchiveException 106; "precisam ser recuperados" = 105).

Estado em 28/11/2026: a caixa de gordura (2024) convertida **abre no Revit 2024** e sai com o conteúdo idêntico ao `_R2023` de
referência em todos os streams e com todos os códigos de verificação válidos (inclusive o bloco final).

Lote de 322 famílias 2024 (222 de uso real em escritório + 100 da biblioteca do Revit 2024): **322 convertem e são relidas sem
erro** com o catálogo 2023 (29/11/2026). O que foi preciso:
- O stream de elementos nem sempre é `Partitions/0`: o número varia, e há famílias com 2–3 partições (cada uma é
  um stream completo: marcador, blocos, assinatura). Todas são convertidas; o contador de cada `ContentMarker` =
  original − elementos removidos daquela partição (dá o mesmo que a tabela de elementos quando há uma só).
- **Armazenamento extensível** (`ESEntity.m_blob`): o conteúdo NÃO fica sempre no fim do registro — entra na fila
  de objetos como qualquer ponteiro, no formato do `ESSchema` guardado no documento (`ESSchemaStorage` em
  `Global/Latest`): campos em ordem de `m_entryIndex`; recipiente 0 = simples, 1 = `u32 n` + itens. Tipos vistos:
  int, bool, GUIDvalue, TCHAR/AStringWrapper (texto). ElementId convertido 64→32 (não visto ainda). Mapa (2) e
  sub-entidade dão erro explícito. Esquema desconhecido: comportamento antigo (fim do registro).
- **Cabeçalho de `Contents`/miniatura**: magic, versão (27 = 2024, 26 = 2023), `u32 1`, `u32 n` + n bytes, resto.
  Os n bytes variam por família/idioma (43 na maioria, inclusive nas 2023 nativas; o 70 da referência é do
  rvtconvert). Só a versão muda. Copiar o cabeçalho da caixa para todas quebrava as de cabeçalho diferente.
- **`Global/DocumentIncrementTable`**: um `DocumentIncrement` por gravação (`m_increments[i]`); o `m_totalElements`
  dele é a contagem do stream `Partitions/<i>`. Só as gravações i que ainda têm `Partitions/i` mudam: o total e as
  versões com esse mesmo valor viram a contagem nova. As outras (histórico) ficam, mesmo com o mesmo número.
  (Antes tudo virava o total geral: com várias partições o Revit 2024 recusava. Conferido com 3 referências.)
- `ADocument.m_storedByRevitBuild`: troca a última entrada pela do 2023 se ela for de versão > 2023; se for mais
  antiga (ex.: 2021), acrescenta.
- `m_oaDrawFilters`: **toda** posição vazia vira `MassingDrawFilter` (posição 1 em plantas/cortes, 2 em vista 3D).
- `FamilyParamsOrderCell.m_sortedParams`: 2024 ordena pelo texto do grupo, 2023 pelo id (crescente; -1 por último).
- `ElectricalLoadClassification`: 2024 tem `m_signitureType`, 2023 tem `m_motor`/`m_spare` (1 → motor, visto;
  2 → reserva, hipótese). `regras.DERIVADOS`.
- **Folga no modo encurtado**: com o campo de 13 bits zerado, o leitor do Revit descarta os últimos bits antes da
  paridade (medido: m=4 entre 5 e 12 bits; m=11 entre 46 e 53). Se o gzip encosta ali → "dados precisam ser
  recuperados" (CArchiveException 105). O gravador deixa ≥ 64 bits (`rfa_io.FOLGA_ENCURTADO`). Só depende de T:
  mesmos dados com T maior abrem.
- Código do último bloco com m = 3 (h = x³+x²+1) aparece em blocos < 82 bytes do rvtconvert; o gravador não usa.
- **Grupos de parâmetro**: tabela completa (123) do enum público `BuiltInParameterGroup` da API do Revit 2024; o texto é o
  nome em camelCase (exceção `PG_GEOMETRY` = `dimensions`); aceita prefixo `autodesk.revit.group:` também.
  Antes, grupos fora das 11 conhecidas viravam -1 sem aviso.
Removidos sem teste no Revit ainda: `ScheduleInstanceBaseOnSheetsTracker` (16 famílias; uma abriu no lote 1).

**29/11/2026: as 322 famílias do lote convertidas e abertas uma a uma no Revit 2024 (`revit_teste/rodar.sh`):
322 abriram, 0 falharam.** As 3 referências novas do rvtconvert (ElétricaComando, Válvula de Pé,
AS_EXT_BEAM_R) batem campo a campo com a nossa conversão (só difere o byte do cabeçalho que mantemos de propósito).

Amostra do lote (7 famílias: com tabela removida, a maior, partição ≠ 0, mais avisos,
sem remoção e 2 da biblioteca): **todas abriram no Revit 2024** (29/11/2026).

Contêiner OLE ainda é cópia do original (ordem/datas); a referência é montada do zero.

## Projetos (.rvt) e origens 2025, 2026 e 2027 (dezembro/2026)

O mesmo conversor serve para `.rvt` (a saída mantém a extensão). Projetos têm várias partições (`Partitions/N`,
uma por gravação incremental, carregadas da mais nova para a mais antiga) e tudo o que vale para família vale aqui.

- **Folga do último bloco encurtado**: 64 bits não bastam. Duas partições m=7 com folga de 65 bits deram
  CArchiveException 105 (varredura: ≤ 65 falha, ≥ 73 abre; o Revit grava até 77). `FOLGA_ENCURTADO = 128`.
  A mesma folga vale no **modo cheio**: com 4 bits (m=11, d=207, T=52967, família 2027 da biblioteca) o Revit
  acusou "correção ambígua, distância 2" e "arquivo curto demais" na partição (105); com a folga, abre.
- **Armazenamento extensível**: o GUID do esquema pode começar com 2 bytes que coincidem com um número de classe
  válido — o GUID conhecido é conferido primeiro. Recipiente 2 (mapa) = `u32 n` + n `std::pair<chave, valor>`.
- **2027 — campos transitórios**: o catálogo passa a listar campos que não vão para o arquivo, marcados com o bit
  0x02 no terceiro byte do tipo (`objeto.nao_gravado`). Sem pular esses campos, "quantidade absurda".
- **2025+ — renomeações com troca de tipo** (`converte.de_para` / `adapta`): `m_x` → `m_xXYZ` (objeto `XYZ` com
  `m_xyz` de 3 doubles); `m_hash` → `m_hashNative` (int64 → `LongPair` 2×u32); `..._hash` → `..._hashAString`
  (texto → `GUIDvalue`); `Outline2d.m_minmax` → `m_minMax`; 2027 `BrowserOrganization.m_sortParamId` →
  `m_sortParameter` e `BrowserFolderDefinition.m_paramId` → `m_parameter` (`AggregatedParameter`: o 1º item de
  `m_paramIdPath` é o id antigo). Mudança de classe-base: os campos são casados pelo nome em toda a cadeia.
- **Objetos de classe que o 2023 não tem** dentro de listas de ponteiros (ex.: `ViewPositionInfo`,
  `IfcCategoryTemplateTracking`): saem da lista (ponteiro nulo no meio dela o Revit não aceita) e as referências
  posteriores a eles viram nulo.
- **Especificações, unidades, símbolos e categorias novos** (2025–2027): saem de `m_formatOptionsMap` e de
  `m_categoryIds`. A lista do que o 2024 conhece vem da API dele (`revit_teste/dump_api.py` → `conhecidos_2024.json`).
- **Versão interna de atualização**: o 2027 grava 2663 em `DevBranchInfo.m_syncVersion` e no fim de
  `DocumentHistory.m_upgradeVersions`; o 2023 conhece até 2662 (`regras.VERSAO_SYNC_2023`).
- `ADocument.m_storedByRevitBuild`: saem todas as gravações de versão > 2023 e a do 2023 entra no fim.
- **2026+ `BrowserOrganizationTracking`**: os três ids (vistas, folhas, tabelas) viraram o mapa
  `m_currentBrOrgTypeToBrOrgMap` (0 = vistas, 1 = folhas; sem entrada = -1).
- `GeomTable.m_maxSafeTag` e `m_lastCheckedKingsUserModificationDate` (tirados no 2027): -1.
- **Campos que viraram mapa** (`regras.ADAPTA`, valor remontado): `ESSchemaStorage.m_storedSchemas` ←
  `m_schemaUsageMap` (2025+: GUID → `SchemaUsageInfo.m_schema`; sem isso os esquemas do armazenamento
  extensível sumiam); `ParamBindingTracking.m_itemSet` ← `m_bindingData` (2027: (categoria, uso) → ids;
  juntados por categoria); `ScheduleSchema.m_headerSet` ← `m_headerMap` (2027); `MEPNetworkTracker` e
  `DaltonNetwork` (2025+: `NetworkSegmentId` → `m_elementId`). Renomeados simples: `ColumnJoinGStep.m_bBox*`,
  `RbsDuctSettingsElem.m_dAirViscosity`, `NetworkSegmentData.m_reynoldNumber`,
  `ExternallyTaggedGeometryCell`, `BrowserFilter.m_paramId`.
- **Etiquetas (`IndependentTag`) no 2025+**: o campo `m_taggedEntitiesCell` e o `m_leaderEndCondition` saíram da
  classe; as referências foram para a célula `TagReferencesWithLeaderCell` na `m_cellList` do elemento (lista
  `m_references` de `TagReferenceWithLeader` = `m_referenceIdKey{m_hostOrLinkElemId, m_subElemKey}` +
  `m_needReconcile` + os campos do chamador), mais uma `TagHeadCell` (posição relativa da cabeça; o 2023 usa a
  `TagOrientationCell`). `regras.DERIVADOS_VALOR` remonta o `TaggedEntitiesCell` do 2023 (`TaggedElem`, ou
  `TaggedSubElem` quando `m_subElemKey` ≠ -1) e o `m_leaderEndCondition`. Sem isso as etiquetas abriam vazias
  (`GetTaggedReferences().Count == 0`); `abrir_no_revit.py` conta as vazias.
- Células descartadas sem perda: `ArcElemCell` (sem campos), `ViewPositionInfo` (modo de edição),
  `CustomElementTracking`/`CustomElement`, `RbsCableType` (tipos de cabo do 2027, sem equivalente).
- Último bloco do leitor: d pode ser 1 a menos que a fórmula (bloco de 63 bytes com m=3, d=71 numa biblioteca
  2025); o leitor testa d e d−1.
- **Cabeçalho de `Contents` no 2025+**: só `magic, versão, u32 1, u32 0, magic, tamanho` (24 bytes). O 2023 espera o
  bloco do meio (`u32 n` + n bytes + bloco fixo) e sem ele dá "acesso além do fim" (CArchiveException 3) logo na
  abertura. Remontado igual à referência (`conversor.CONTENTS_2023_MEIO`).
- **`BasicFileInfo`**: no cabeçalho binário o build vem depois do seu tamanho (u32); bibliotecas 2025 têm build de
  22 caracteres (`0_0_20231216_1515(x64)`), então o tamanho é regravado (senão o Revit não lê a versão).
- **"Ambiguous error correction, distance = 2" / "bad bits, but only in a checksum"** (DBG_INFO no journal, uma
  vez por sessão): vem dos streams com último bloco **encurtado** (híbridos com a referência: `ContentDocuments`,
  `DocumentIncrementTable`, `ElemTable`, `History`; os de bloco cheio não dão). O Revit grava o encurtado com T
  mínimo (3–5 bits entre os dados e a paridade, com valores que não decifrei); nós deixamos ≥ 128 bits zero
  (`FOLGA_ENCURTADO`). O arquivo abre e os dados chegam íntegros — o Revit só aponta os bits da soma.
- **Vínculos Revit de versão posterior** (`TransmissionData`: `u32` nº de caracteres + XML UTF-16LE, sem código
  de verificação): um hidro/elétrico 2027 que vincula a arquitetura 2027 falhava inteiro ao abrir no 2024 com
  "The model was saved by a later version of Revit" — o erro é do vínculo (journal: `loadLinkedDocuments` →
  `openFromModelPath [arquitetura]` → ArchiveException 103), não do projeto. `Conversao.vinculos` lê o
  `BasicFileInfo` do arquivo vinculado (se existir) e, quando o formato é > 2023, grava `DesiredLoadState` =
  `Unloaded` e `isTransmitted="true"` (só o estado desejado, sem o `isTransmitted`, o Revit ignora). O projeto
  abre com o vínculo descarregado; é só recarregá-lo apontando para a arquitetura convertida.
- **Resultado final (06/12/2026)**: 1375 famílias e 48 projetos (22 de 2024, 12 de 2025, 2 de 2026, 12 de 2026/2027,
  arquitetura, hidro, elétrico e piscina) convertidos e abertos no Revit 2024 como versão 2023, nenhuma etiqueta
  vazia. Contra os originais (contagens por categoria, vistas, etiquetas e cargas): 21 iguais,
  24 só com as diferenças conhecidas abaixo (vistas, etiquetas e cargas dos quadros iguais), 2 sem original (2026)
  e 1 com perda real: 1 tubo num projeto hidrossanitário de 2026 (ver "O tubo que some").
- **Revalidação de 08/12/2026** (os 26 projetos de 2025 em diante reconvertidos com `m_baseElementId` correto e
  vínculos de versão posterior descarregados): os 26 abriram no Revit 2024 como 2023, nenhuma etiqueta vazia, e com
  as mesmas contagens da conversão anterior. Contra os originais: 25 só com diferenças conhecidas e o mesmo tubo do
  projeto hidrossanitário de 2026. Os dois projetos de versão 2026 (sem 2026 instalado) foram comparados com cópias
  abertas no 2027: 212/212 e 210/210 vistas, 51/51 e 50/50 etiquetas. Um projeto elétrico editado depois da cópia
  de referência, comparado com uma cópia nova aberta no 2027, também só tem diferenças conhecidas (99/99 vistas,
  288/288 etiquetas, cargas iguais).
- **Diferenças de contagem que não são perda** (conferidas id a id, a partir das listas que `abrir_no_revit.py`
  grava em `revit_teste/ids/`):
  - "Tabelas de painéis" some das categorias: as `PanelScheduleView` continuam lá (mesmos ids, vistas iguais), só
    que no 2024 elas não têm categoria (a categoria é do 2027).
  - Circuitos: o 2027 conta os circuitos reserva/espaço em "Circuitos elétricos"; o 2024 os põe em "Peças
    elétricas de reposição/Circuitos de reposição" (a soma é a mesma).
  - Cotas `LinearDimension`/`RadialDimension` viram `Dimension` (classe da API, mesmo id).
  - Tabelas de carga AVAC 50 → 25: `BuildingOperatingYearSchedule` não existe no 2023.
  - Alguns elementos únicos e tabelas são recriados pelo Revit na atualização com ids novos e na mesma quantidade
    (`ViewSchedule` + `ScheduleSheetInstance`, `NumberingSchema`, `FabricationServiceSettings`,
    `SSEPointVisibilitySettings`, estilos de linha).
  - Elementos internos sem categoria do 2027 (`CustomElement`, rastreadores etc.).
- **Varredura que falha na atualização para o 2024** ("Não é possível criar a varredura", resolvida pelo Revit
  excluindo a forma da família): aparece em famílias de modelo (Sofá Grande, Curva de Transposição, Bucha de
  Redução Aquatherm) ao abrir no 2024 o projeto convertido. As mesmas famílias, extraídas, convertidas sozinhas e
  carregadas num projeto 2024 nativo, não falham; tabelas de consulta (38 linhas) e os 69 parâmetros/fórmulas da
  bucha chegam idênticos (`revit_teste/extrair_familias.py`, `ciclar_tipos.py`, `recarregar_familia.py`,
  `tabelas_familia.py`). Não some elemento do projeto por causa delas.
- **O tubo que some num projeto hidrossanitário de 2026** (id 3671375, 166 mm entre duas curvas de 45°, numa prumada
  0,1° fora do prumo): na regeneração da atualização para o 2024 as duas curvas andam 0,6 mm em x e o Revit acusa
  "o tubo foi modificado para a direção oposta" e o apaga (FaultyAtomsCheck em `RbsPipeCurve`). Os registros do
  tubo e das curvas chegam iguais aos do original, campo a campo, fora os campos que não existem no 2023
  ; os vizinhos e as conexões, idem. É a regeneração do
  2024 resolvendo diferente uma geometria no limite da tolerância; o tubo se redesenha entre as duas curvas.
  Em 08/12: já no original aberto no 2027 a curva 3671404 está inclinada 0,107°
  (direção do conector 0,0018615; 0; 0,999998) enquanto o tubo vertical 3671388 ligado a ela está a prumo (0; 0; 1);
  no 2024 a regeneração alinha o tubo à curva e a prumada anda ~0,6 mm em x. Ou seja, a inconsistência já está no
  modelo original. Falta confirmar se o próprio 2027 apaga o tubo ao regenerar essa prumada.
- `MEPAnalyticalModelCell.m_baseElementId` (2023/2024; saiu no 2025): segmento-base da rede do elemento. Vem do
  `MEPNetworkTracker.m_component2BaseSegmentMap` (`Conversao.base_da_rede`) ou, sem entrada, o próprio elemento
  (`regras._base_do_elemento`); antes ia 0 (id inválido) em todo tubo e conexão.
- Diferenças conhecidas que ficam (o Revit abre): `PropagationFilterData.m_atomType` (os números de átomo
  mudaram: 2027 0x586 = 2023 0x584; 0x620 não existe no 2023) e `GFilling.m_flags` (rvtconvert põe 4 em 6 faces).

Ferramentas: `comparar.py` (stream a stream contra uma referência), `revit_teste/rodar.sh` (`REVIT=2025`/`2027`
abre os originais no Revit nativo para comparar as contagens). Método que mais rendeu: arquivos híbridos (a
referência com um único stream nosso de cada vez) para achar o stream que o Revit recusa.

## Arquivos

- `rfa_io.py` (contêiner, código de verificação, gzip), `esquema.py` (catálogo), `objeto.py` (leitor),
  `converte.py` (gravador entre catálogos), `regras.py`, `particao.py` (elementos), `conversor.py`, `comparar.py`.
- `catalogo.py` + `catalogo_2023.json`: o catálogo de classes do Revit 2023.0 (build 20211215) descrito em JSON;
  `catalogo.py` monta o binário de novo, byte a byte. As atualizações do 2023 de 2022-05 em diante gravam outro
  catálogo; o conversor usa o do 2023.0 porque qualquer 2023 abre arquivos dele.
- `conhecidos_2024.json`: especificações, unidades, símbolos e categorias que a API do Revit 2024 conhece.
- `lote.py` (converte e relê uma pasta ou lista), `revit_teste/` (abre os convertidos num Revit sem tela).
