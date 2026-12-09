# -*- coding: utf-8 -*-
"""Regras da conversao para 2023 que nao saem so do catalogo de classes.
Aprendidas comparando os originais com os _R2023 de referencia."""
import io, json, os, re, struct

# o que o Revit 2024 conhece (tirado da API dele por revit_teste/dump_api.py): especificacoes, unidades, simbolos e
# as categorias/parametros internos que so aparecem do 2025 em diante
_CONHECIDOS = json.load(io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "conhecidos_2024.json"),
                                encoding="utf-8"))
SPECS_2024 = set(_CONHECIDOS["specs"])
UNIDADES_2024 = set(_CONHECIDOS["unidades"])
SIMBOLOS_2024 = set(_CONHECIDOS["simbolos"])


def sem_versao(t):
    """'autodesk.spec.aec:length-2.0.0' -> 'autodesk.spec.aec:length'"""
    return re.sub(r"-\d+\.\d+\.\d+$", u"", t)

BUILD_2023 = u"20211215_1100(x64)"
# cabecalho dos streams Contents e RevitPreview4.0 no 2023 (87 bytes; depois vem um u32 do proprio arquivo)
CABECALHO_2023 = bytes.fromhex("621922051a000000010000000100000070020000000800000001000100010001000200020004000400040004000400040008000800080008000a00000000000000020000000900d8210000001000000000000062192205")

HISTORICO_2023 = u"Revit 2023 - Preview Pre-Release 2023 (2023.000) : " + BUILD_2023

# categorias internas criadas depois do 2023 (ids negativos)
CATEGORIAS_NOVAS = {-2001107, -2001106, -2001105, -2001104, -2001103, -2001102, -2001101, -2001099}
# + as do 2025/2026/2027 (as que a API do 2025 e do 2027 tem e a do 2024 nao)
CATEGORIAS_NOVAS |= set(_CONHECIDOS["categorias_novas_2025_2027"])

# quantidade de "elementos unicos" que o 2023 conhece
N_UNICOS_2023 = 85

# (classe no destino, campo no destino) -> campo na origem
RENOMEADOS = {
    ("ParamDef", "m_groupElemId"): "m_groupTypeId",
    ("GroupAndParamsPair", "m_groupId"): "m_groupTypeId",
    ("TreeItemData", "m_id"): "m_identifier",
    ("TreeItemData", "m_parentIdOrOtherData"): "m_parentOrOtherDataId",
    # 2027: o id do parametro virou AggregatedParameter (m_paramIdPath[0] = o id antigo; referencia FUSATI)
    ("BrowserOrganization", "m_sortParamId"): "m_sortParameter",
    ("BrowserFolderDefinition", "m_paramId"): "m_parameter",
    ("BrowserFilter", "m_paramId"): "m_parameter",
    # renomeados sem mudar o tipo (ou com troca tratada em ADAPTA / converte.adapta)
    ("ColumnJoinGStep", "m_bBoxMax"): "m_xyzBoxMax",
    ("ColumnJoinGStep", "m_bBoxMin"): "m_xyzBoxMin",
    ("RbsDuctSettingsElem", "m_dAirViscosity"): "m_airDynamicViscosity",
    ("NetworkSegmentData", "m_reynoldNumber"): "m_reynoldsNumber",
    ("ExternallyTaggedGeometryCell", "m_externalGeometryIdToGeometryObjectMap"): "m_externalGeometryMap",
    ("ESSchemaStorage", "m_storedSchemas"): "m_schemaUsageMap",
    ("ParamBindingTracking", "m_itemSet"): "m_bindingData",
    ("ScheduleSchema", "m_headerSet"): "m_headerMap",
    ("MEPNetworkTracker", "m_component2BaseElementMap"): "m_component2BaseSegmentMap",
    ("DaltonNetwork", "m_baseElementId"): "m_baseSegmentId",
}

# classes que nao existem no 2023 e sao gravadas como outra
CLASSES_TROCADAS = {"DrawOrderMgr3dFamily": "DrawOrderMgr"}

# grupo de parametros: no 2024 e um texto (ForgeTypeId), no 2023 e um id interno (BuiltInParameterGroup).
# Valores lidos do enum da RevitAPI.dll do 2024; o texto e o nome do enum em camelCase (unica excecao:
# PG_GEOMETRY = dimensions). A regra reproduz as 11 entradas tiradas antes das referencias _R2023.
GRUPOS = {
    u"": -1,
    u"autodesk.parameter.group:identityData-1.0.0": -5000100,  # PG_IDENTITY_DATA
    u"autodesk.parameter.group:dimensions-1.0.0": -5000101,  # PG_GEOMETRY
    u"autodesk.parameter.group:construction-1.0.0": -5000103,  # PG_CONSTRUCTION
    u"autodesk.parameter.group:graphics-1.0.0": -5000104,  # PG_GRAPHICS
    u"autodesk.parameter.group:materials-1.0.0": -5000105,  # PG_MATERIALS
    u"autodesk.parameter.group:underlay-1.0.0": -5000106,  # PG_UNDERLAY
    u"autodesk.parameter.group:stairTreads-1.0.0": -5000107,  # PG_STAIR_TREADS
    u"autodesk.parameter.group:stairRisers-1.0.0": -5000108,  # PG_STAIR_RISERS
    u"autodesk.parameter.group:stairStringers-1.0.0": -5000109,  # PG_STAIR_STRINGERS
    u"autodesk.parameter.group:electricalEngineering-1.0.0": -5000110,  # PG_ELECTRICAL_ENGINEERING
    u"autodesk.parameter.group:plumbing-1.0.0": -5000111,  # PG_PLUMBING
    u"autodesk.parameter.group:structural-1.0.0": -5000112,  # PG_STRUCTURAL
    u"autodesk.parameter.group:mechanical-1.0.0": -5000113,  # PG_MECHANICAL
    u"autodesk.parameter.group:phasing-1.0.0": -5000114,  # PG_PHASING
    u"autodesk.parameter.group:constraints-1.0.0": -5000119,  # PG_CONSTRAINTS
    u"autodesk.parameter.group:pattern-1.0.0": -5000120,  # PG_PATTERN
    u"autodesk.parameter.group:viewExtents-1.0.0": -5000121,  # PG_VIEW_EXTENTS
    u"autodesk.parameter.group:viewCamera-1.0.0": -5000122,  # PG_VIEW_CAMERA
    u"autodesk.parameter.group:text-1.0.0": -5000123,  # PG_TEXT
    u"autodesk.parameter.group:electricalLighting-1.0.0": -5000124,  # PG_ELECTRICAL_LIGHTING
    u"autodesk.parameter.group:electricalLoads-1.0.0": -5000125,  # PG_ELECTRICAL_LOADS
    u"autodesk.parameter.group:mechanicalLoads-1.0.0": -5000126,  # PG_MECHANICAL_LOADS
    u"autodesk.parameter.group:mechanicalAirflow-1.0.0": -5000127,  # PG_MECHANICAL_AIRFLOW
    u"autodesk.parameter.group:structuralAnalysis-1.0.0": -5000128,  # PG_STRUCTURAL_ANALYSIS
    u"autodesk.parameter.group:energyAnalysis-1.0.0": -5000129,  # PG_ENERGY_ANALYSIS
    u"autodesk.parameter.group:electrical-1.0.0": -5000130,  # PG_ELECTRICAL
    u"autodesk.parameter.group:ifc-1.0.0": -5000131,  # PG_IFC
    u"autodesk.parameter.group:curtainGridVert-1.0.0": -5000133,  # PG_CURTAIN_GRID_VERT
    u"autodesk.parameter.group:curtainGrid1-1.0.0": -5000134,  # PG_CURTAIN_GRID_1
    u"autodesk.parameter.group:curtainGridHoriz-1.0.0": -5000135,  # PG_CURTAIN_GRID_HORIZ
    u"autodesk.parameter.group:curtainGrid2-1.0.0": -5000136,  # PG_CURTAIN_GRID_2
    u"autodesk.parameter.group:curtainMullionVert-1.0.0": -5000137,  # PG_CURTAIN_MULLION_VERT
    u"autodesk.parameter.group:curtainMullion1-1.0.0": -5000138,  # PG_CURTAIN_MULLION_1
    u"autodesk.parameter.group:curtainMullionHoriz-1.0.0": -5000139,  # PG_CURTAIN_MULLION_HORIZ
    u"autodesk.parameter.group:curtainMullion2-1.0.0": -5000140,  # PG_CURTAIN_MULLION_2
    u"autodesk.parameter.group:curtainGrid-1.0.0": -5000141,  # PG_CURTAIN_GRID
    u"autodesk.parameter.group:rebarSystemLayers-1.0.0": -5000143,  # PG_REBAR_SYSTEM_LAYERS
    u"autodesk.parameter.group:rebarArray-1.0.0": -5000144,  # PG_REBAR_ARRAY
    u"autodesk.parameter.group:analyticalModel-1.0.0": -5000145,  # PG_ANALYTICAL_MODEL
    u"autodesk.parameter.group:translationIn-1.0.0": -5000146,  # PG_TRANSLATION_IN
    u"autodesk.parameter.group:rotationAbout-1.0.0": -5000147,  # PG_ROTATION_ABOUT
    u"autodesk.parameter.group:fireProtection-1.0.0": -5000148,  # PG_FIRE_PROTECTION
    u"autodesk.parameter.group:title-1.0.0": -5000149,  # PG_TITLE
    u"autodesk.parameter.group:trussFamilyVertWeb-1.0.0": -5000150,  # PG_TRUSS_FAMILY_VERT_WEB
    u"autodesk.parameter.group:trussFamilyDiagWeb-1.0.0": -5000151,  # PG_TRUSS_FAMILY_DIAG_WEB
    u"autodesk.parameter.group:trussFamilyTopChord-1.0.0": -5000152,  # PG_TRUSS_FAMILY_TOP_CHORD
    u"autodesk.parameter.group:trussFamilyBottomChord-1.0.0": -5000153,  # PG_TRUSS_FAMILY_BOTTOM_CHORD
    u"autodesk.parameter.group:profile-1.0.0": -5000154,  # PG_PROFILE
    u"autodesk.parameter.group:profile1-1.0.0": -5000155,  # PG_PROFILE_1
    u"autodesk.parameter.group:profile2-1.0.0": -5000156,  # PG_PROFILE_2
    u"autodesk.parameter.group:greenBuilding-1.0.0": -5000157,  # PG_GREEN_BUILDING
    u"autodesk.parameter.group:patternApplication-1.0.0": -5000158,  # PG_PATTERN_APPLICATION
    u"autodesk.parameter.group:lightPhotometrics-1.0.0": -5000159,  # PG_LIGHT_PHOTOMETRICS
    u"autodesk.parameter.group:slabShapeEdit-1.0.0": -5000160,  # PG_SLAB_SHAPE_EDIT
    u"autodesk.parameter.group:analysisResults-1.0.0": -5000161,  # PG_ANALYSIS_RESULTS
    u"autodesk.parameter.group:display-1.0.0": -5000162,  # PG_DISPLAY
    u"autodesk.parameter.group:curtainGridU-1.0.0": -5000163,  # PG_CURTAIN_GRID_U
    u"autodesk.parameter.group:curtainGridV-1.0.0": -5000164,  # PG_CURTAIN_GRID_V
    u"autodesk.parameter.group:adskModelProperties-1.0.0": -5000165,  # PG_ADSK_MODEL_PROPERTIES
    u"autodesk.parameter.group:area-1.0.0": -5000166,  # PG_AREA
    u"autodesk.parameter.group:conceptualEnergyData-1.0.0": -5000167,  # PG_CONCEPTUAL_ENERGY_DATA
    u"autodesk.parameter.group:fitting-1.0.0": -5000168,  # PG_FITTING
    u"autodesk.parameter.group:energyAnalysisDetailedAndConceptualModels-1.0.0": -5000169,  # PG_ENERGY_ANALYSIS_DETAILED_AND_CONCEPTUAL_MODELS
    u"autodesk.parameter.group:energyAnalysisDetailedModel-1.0.0": -5000170,  # PG_ENERGY_ANALYSIS_DETAILED_MODEL
    u"autodesk.parameter.group:energyAnalysisConceptualModel-1.0.0": -5000171,  # PG_ENERGY_ANALYSIS_CONCEPTUAL_MODEL
    u"autodesk.parameter.group:flexible-1.0.0": -5000172,  # PG_FLEXIBLE
    u"autodesk.parameter.group:general-1.0.0": -5000173,  # PG_GENERAL
    u"autodesk.parameter.group:electricalCircuiting-1.0.0": -5000174,  # PG_ELECTRICAL_CIRCUITING
    u"autodesk.parameter.group:data-1.0.0": -5000175,  # PG_DATA
    u"autodesk.parameter.group:conceptualEnergyDataBuildingServices-1.0.0": -5000176,  # PG_CONCEPTUAL_ENERGY_DATA_BUILDING_SERVICES
    u"autodesk.parameter.group:railingSystemFamilyTopRail-1.0.0": -5000177,  # PG_RAILING_SYSTEM_FAMILY_TOP_RAIL
    u"autodesk.parameter.group:railingSystemFamilyHandrails-1.0.0": -5000178,  # PG_RAILING_SYSTEM_FAMILY_HANDRAILS
    u"autodesk.parameter.group:railingSystemFamilySegmentPattern-1.0.0": -5000179,  # PG_RAILING_SYSTEM_FAMILY_SEGMENT_PATTERN
    u"autodesk.parameter.group:railingSystemSegmentPatternRepeat-1.0.0": -5000180,  # PG_RAILING_SYSTEM_SEGMENT_PATTERN_REPEAT
    u"autodesk.parameter.group:railingSystemSegmentPatternRemainder-1.0.0": -5000181,  # PG_RAILING_SYSTEM_SEGMENT_PATTERN_REMAINDER
    u"autodesk.parameter.group:railingSystemSegmentPosts-1.0.0": -5000182,  # PG_RAILING_SYSTEM_SEGMENT_POSTS
    u"autodesk.parameter.group:railingSystemSegmentUGrid-1.0.0": -5000183,  # PG_RAILING_SYSTEM_SEGMENT_U_GRID
    u"autodesk.parameter.group:railingSystemSegmentVGrid-1.0.0": -5000184,  # PG_RAILING_SYSTEM_SEGMENT_V_GRID
    u"autodesk.parameter.group:support-1.0.0": -5000185,  # PG_SUPPORT
    u"autodesk.parameter.group:visibility-1.0.0": -5000186,  # PG_VISIBILITY
    u"autodesk.parameter.group:overallLegend-1.0.0": -5000187,  # PG_OVERALL_LEGEND
    u"autodesk.parameter.group:insulation-1.0.0": -5000188,  # PG_INSULATION
    u"autodesk.parameter.group:lining-1.0.0": -5000189,  # PG_LINING
    u"autodesk.parameter.group:systemtypeRisedrop-1.0.0": -5000190,  # PG_SYSTEMTYPE_RISEDROP
    u"autodesk.parameter.group:analyticalAlignment-1.0.0": -5000191,  # PG_ANALYTICAL_ALIGNMENT
    u"autodesk.parameter.group:analyticalProperties-1.0.0": -5000192,  # PG_ANALYTICAL_PROPERTIES
    u"autodesk.parameter.group:nodes-1.0.0": -5000193,  # PG_NODES
    u"autodesk.parameter.group:length-1.0.0": -5000194,  # PG_LENGTH
    u"autodesk.parameter.group:splitProfileDimensions-1.0.0": -5000195,  # PG_SPLIT_PROFILE_DIMENSIONS
    u"autodesk.parameter.group:stairsCalculatorRules-1.0.0": -5000196,  # PG_STAIRS_CALCULATOR_RULES
    u"autodesk.parameter.group:stairsTreadsRisers-1.0.0": -5000197,  # PG_STAIRS_TREADS_RISERS
    u"autodesk.parameter.group:termination-1.0.0": -5000198,  # PG_TERMINATION
    u"autodesk.parameter.group:railingSystemSecondaryFamilyHandrails-1.0.0": -5000199,  # PG_RAILING_SYSTEM_SECONDARY_FAMILY_HANDRAILS
    u"autodesk.parameter.group:stairsOpenEndConnection-1.0.0": -5000200,  # PG_STAIRS_OPEN_END_CONNECTION
    u"autodesk.parameter.group:stairsSupports-1.0.0": -5000201,  # PG_STAIRS_SUPPORTS
    u"autodesk.parameter.group:stairsWinders-1.0.0": -5000202,  # PG_STAIRS_WINDERS
    u"autodesk.parameter.group:continuousrailBeginBottomExtension-1.0.0": -5000203,  # PG_CONTINUOUSRAIL_BEGIN_BOTTOM_EXTENSION
    u"autodesk.parameter.group:continuousrailEndTopExtension-1.0.0": -5000204,  # PG_CONTINUOUSRAIL_END_TOP_EXTENSION
    u"autodesk.parameter.group:segmentsFittings-1.0.0": -5000205,  # PG_SEGMENTS_FITTINGS
    u"autodesk.parameter.group:divisionGeometry-1.0.0": -5000206,  # PG_DIVISION_GEOMETRY
    u"autodesk.parameter.group:geometryPositioning-1.0.0": -5000207,  # PG_GEOMETRY_POSITIONING
    u"autodesk.parameter.group:reference-1.0.0": -5000208,  # PG_REFERENCE
    u"autodesk.parameter.group:fabricationProductData-1.0.0": -5000210,  # PG_FABRICATION_PRODUCT_DATA
    u"autodesk.parameter.group:forces-1.0.0": -5000211,  # PG_FORCES
    u"autodesk.parameter.group:moments-1.0.0": -5000212,  # PG_MOMENTS
    u"autodesk.parameter.group:primaryEnd-1.0.0": -5000213,  # PG_PRIMARY_END
    u"autodesk.parameter.group:secondaryEnd-1.0.0": -5000214,  # PG_SECONDARY_END
    u"autodesk.parameter.group:releasesMemberForces-1.0.0": -5000216,  # PG_RELEASES_MEMBER_FORCES
    u"autodesk.parameter.group:energyAnalysisAdvanced-1.0.0": -5000217,  # PG_ENERGY_ANALYSIS_ADVANCED
    u"autodesk.parameter.group:couplerArray-1.0.0": -5000218,  # PG_COUPLER_ARRAY
    u"autodesk.parameter.group:energyAnalysisBuildingData-1.0.0": -5000219,  # PG_ENERGY_ANALYSIS_BUILDING_DATA
    u"autodesk.parameter.group:energyAnalysisRoomSpaceData-1.0.0": -5000220,  # PG_ENERGY_ANALYSIS_ROOM_SPACE_DATA
    u"autodesk.parameter.group:energyAnalysisBldgConsMtlThermalProps-1.0.0": -5000221,  # PG_ENERGY_ANALYSIS_BLDG_CONS_MTL_THERMAL_PROPS
    u"autodesk.parameter.group:structuralSectionGeometry-1.0.0": -5000225,  # PG_STRUCTURAL_SECTION_GEOMETRY
    u"autodesk.parameter.group:geoLocation-1.0.0": -5000226,  # PG_GEO_LOCATION
    u"autodesk.parameter.group:routeAnalysis-1.0.0": -5000227,  # PG_ROUTE_ANALYSIS
    u"autodesk.parameter.group:wallCrossSectionDefinition-1.0.0": -5000228,  # PG_WALL_CROSS_SECTION_DEFINITION
    u"autodesk.parameter.group:primaryUnits-1.0.0": -5000229,  # PG_PRIMARY_UNITS
    u"autodesk.parameter.group:alternateUnits-1.0.0": -5000230,  # PG_ALTERNATE_UNITS
    u"autodesk.parameter.group:electricalAnalysis-1.0.0": -5000231,  # PG_ELECTRICAL_ANALYSIS
    u"autodesk.parameter.group:lifeSafety-1.0.0": -5000232,  # PG_LIFE_SAFETY
    u"autodesk.parameter.group:toposolidSubdivision-1.0.0": -5000233,  # PG_TOPOSOLID_SUBDIVISION
}
# ultima versao de atualizacao interna que o 2023 conhece (DevBranchInfo.m_syncVersion / DocumentHistory.
# m_upgradeVersions). O 2027 grava 2663; a referencia FUSATI (rvtconvert) volta para 2662 e tira o 2663 da lista.
VERSAO_SYNC_2023 = 2662

CAMPOS_TROCADOS = {("DevBranchInfo", "m_syncVersion"), ("DocumentStorageIndexImpl", "m_softwareVersion")}


def troca_mexe(classe, nome):
    """Se Regras.troca pode mudar este campo (nos outros o conversor nem chama a troca)."""
    return (classe, nome) in CAMPOS_DE_GRUPO or (classe, nome) in CAMPOS_TROCADOS


CAMPOS_DE_GRUPO = {("ParamDef", "m_groupElemId"), ("GroupAndParamsPair", "m_groupId")}

# valor de campos que so existem no 2023, quando nao e zero
PADROES = {("ViewDisplayModel", "m_bShowSurfacePatterns"): b"\x01",
           # 2027 tirou estes campos; a referencia FUSATI (rvtconvert) grava -1
           ("GeomTable", "m_maxSafeTag"): b"\xff\xff\xff\xff",
           ("GeomTable", "m_lastCheckedKingsUserModificationDate"): b"\xff\xff\xff\xff"}


def _assinatura(campos):
    v = campos.get("m_signitureType")
    return struct.unpack("<i", v)[0] if isinstance(v, bytes) and len(v) == 4 else 0


# campos que so existem no 2023, calculados a partir de outros campos do 2024: (classe, campo) -> f(campos origem)
DERIVADOS = {
    # 2024 trocou os booleanos por m_signitureType: 1 = motor (visto na referencia: "Moteur");
    # 2 = reserva (hipotese pelo nome do campo, ainda nao visto)
    ("ElectricalLoadClassification", "m_motor"): lambda c: b"\x01" if _assinatura(c) == 1 else b"\x00",
    ("ElectricalLoadClassification", "m_spare"): lambda c: b"\x01" if _assinatura(c) == 2 else b"\x00",
    # 2026+: os tres ids viraram o mapa m_currentBrOrgTypeToBrOrgMap (tipo -> organizacao). Referencia FUSATI:
    # 0 = vistas, 1 = folhas; sem entrada = -1. 2 = tabelas (pela ordem; ainda nao visto)
    ("BrowserOrganizationTracking", "m_currentBrOrgViews"): lambda c: _org_navegador(c, 0),
    ("BrowserOrganizationTracking", "m_currentBrOrgSheets"): lambda c: _org_navegador(c, 1),
    ("BrowserOrganizationTracking", "m_currentBrOrgSchedules"): lambda c: _org_navegador(c, 2),
}


def _vet(val):
    return val[1] if isinstance(val, tuple) and val and val[0] == "vet" else []


def _esquemas(val):
    # 2025+: mapa GUID -> SchemaUsageInfo{m_contentDocsKeys, m_schema, m_usedInHost}; o 2023 guarda GUID -> ESSchema.
    # Todos entram (esquema a mais e inofensivo; entidade sem esquema nao abre)
    out = []
    for it in _vet(val):
        uso = campo(it, "second")
        esq = campo(uso, "m_schema") if isinstance(uso, tuple) and uso and uso[0] == "obj" else None
        if esq is not None:
            out.append(("obj", it[1], [("first", campo(it, "first")), ("second", esq)]))
    return ("vet", out)


def _vinculos(val):
    # 2027: mapa (categoria, uso) -> {m_bindingIds, ...}; o 2023 tem uma lista {m_categoryId, m_bindingIds}
    # (uma por categoria: usos diferentes da mesma categoria sao juntados)
    ordem = []; por_cat = {}
    for it in _vet(val):
        chave = campo(it, "first"); conj = campo(it, "second")
        cat = campo(chave, "m_categoryId") if chave else None
        ids = _vet(campo(conj, "m_bindingIds")) if conj else []
        k = inteiro(cat)
        if k not in por_cat:
            por_cat[k] = (it[1], cat, []); ordem.append(k)
        vistos = {inteiro(x) for x in por_cat[k][2]}
        por_cat[k][2].extend(x for x in ids if inteiro(x) not in vistos)
    return ("vet", [("obj", por_cat[k][0], [("m_categoryId", por_cat[k][1]), ("m_bindingIds", ("vet", por_cat[k][2]))])
                    for k in ordem])


def _segundos(val):
    # mapa int -> ScheduleHeader (2027) -> lista de ScheduleHeader (2023)
    return ("vet", [campo(it, "second") for it in _vet(val)])


def _id_do_segmento(v):
    # NetworkSegmentId{m_elementId, m_segmentId} -> ElementId
    return campo(v, "m_elementId") if isinstance(v, tuple) and v and v[0] == "obj" else v


def _mapa_segmentos(val):
    return ("vet", [("obj", it[1], [("first", _id_do_segmento(campo(it, "first"))),
                                    ("second", _id_do_segmento(campo(it, "second")))]) for it in _vet(val)])


# campos renomeados cujo valor precisa ser remontado: (classe, campo no 2023) -> f(valor da origem)
ADAPTA = {
    ("ESSchemaStorage", "m_storedSchemas"): _esquemas,
    ("ParamBindingTracking", "m_itemSet"): _vinculos,
    ("ScheduleSchema", "m_headerSet"): _segundos,
    ("MEPNetworkTracker", "m_component2BaseElementMap"): _mapa_segmentos,
    ("DaltonNetwork", "m_baseElementId"): _id_do_segmento,
}


def _celula(campos, nome_classe, es):
    """Celula de uma classe na m_cellList do elemento (2025+), ou None."""
    cl = campos.get("m_cellList")
    if not (isinstance(cl, list) and cl and cl[0] == "novo" and cl[3]):
        return None
    for it in _vet(campo(cl[3], "m_cells")):
        if isinstance(it, list) and it and it[0] == "novo" and it[3] and es.classes[it[2]].nome == nome_classe:
            return it
    return None


def _achata(obj):
    """Campos de um objeto e de todas as bases (a derivada vence)."""
    niveis = []
    while isinstance(obj, tuple) and obj and obj[0] == "obj":
        d = dict(obj[2]); niveis.append(d); obj = d.get("<base>")
    out = {}
    for d in reversed(niveis):
        out.update(d)
    out.pop("<base>", None)
    return out


CAMPOS_TAGGED_ENTITY = ("m_elbowOffset", "m_endOffset", "m_displacementElemId", "m_materialElemId",
                        "m_materialTagRegenFlag", "m_isStraightLeader", "m_isLeaderEnabled", "m_needReconcile",
                        "m_shouldRecalcElbowOffset", "m_shouldRecalcEndOffset")


def _etiquetados(campos, es):
    # 2025+: as referencias da etiqueta foram para a celula TagReferencesWithLeaderCell (lista m_references de
    # TagReferenceWithLeader{m_referenceIdKey{m_hostOrLinkElemId, m_subElemKey}, m_needReconcile, folga do chamador});
    # o 2023 tem o objeto m_taggedEntitiesCell (TaggedEntitiesCell) dentro do IndependentTag, com a lista de
    # TaggedElem (ou TaggedSubElem, quando ha subelemento) = TaggedEntity{...} + m_taggedId
    cel = _celula(campos, "TagReferencesWithLeaderCell", es)
    if cel is None or "TaggedElem" not in es.por_nome or "TaggedEntitiesCell" not in es.por_nome:
        return None
    cc = _achata(cel[3])
    n_ent = es.por_nome["TaggedEntity"].num
    itens = []
    for ref in _vet(cc.get("m_references")):
        if not (isinstance(ref, list) and ref and ref[0] == "novo" and ref[3]):
            continue
        rc = _achata(ref[3])
        chave = rc.get("m_referenceIdKey")
        host = campo(chave, "m_hostOrLinkElemId") if chave else None
        sub = campo(chave, "m_subElemKey") if chave else None
        base = ("obj", n_ent, [(k, rc[k]) for k in CAMPOS_TAGGED_ENTITY if k in rc])
        if isinstance(sub, bytes) and sub != b"\xff\xff\xff\xff" and "TaggedSubElem" in es.por_nome:
            corpo = ("obj", es.por_nome["TaggedSubElem"].num,
                     [("<base>", base), ("m_subElementKey", sub), ("m_taggedId", host)])
        else:
            corpo = ("obj", es.por_nome["TaggedElem"].num, [("<base>", base), ("m_taggedId", host)])
        itens.append(["novo", ref[1], corpo[1], corpo])
    ccampos = [(k, cc[k]) for k in ("m_targetToCategoryForAutoTagging", "m_leadersPresentationMode", "m_mergeElbows")
               if k in cc]
    return ("obj", es.por_nome["TaggedEntitiesCell"].num, [("m_taggedEntities", ("vet", itens))] + ccampos)


def _fim_do_chamador(campos, es):
    cel = _celula(campos, "TagReferencesWithLeaderCell", es)
    v = _achata(cel[3]).get("m_leaderEndCondition") if cel else None
    return v if isinstance(v, bytes) else None


# {id do componente: id do segmento-base da rede MEP}, preenchido pelo conversor antes das particoes
# (MEPNetworkTracker.m_component2BaseSegmentMap do 2025+)
BASE_DA_REDE = {}


def _com_inteiro(v, n):
    """Copia de um ElementId (objetos de um campo so ate os bytes) com outro valor."""
    if isinstance(v, tuple) and v and v[0] == "obj" and len(v[2]) == 1:
        nm, x = v[2][0]
        return ("obj", v[1], [(nm, _com_inteiro(x, n))])
    if isinstance(v, (bytes, bytearray)) and len(v) in (4, 8):
        return struct.pack("<q" if len(v) == 8 else "<i", n)
    return v


def _base_do_elemento(campos, es):
    # 2023/2024: MEPAnalyticalModelCell.m_baseElementId = segmento-base da rede do elemento (o proprio elemento,
    # quando ele e a base). O 2025+ tirou o campo; o valor esta no mapa do MEPNetworkTracker. Sem isso ia 0
    # (id invalido) em todo tubo/conexao, e o Revit 2024 chegou a apagar um tubo na atualizacao.
    proprio = None
    for seg in _vet(campos.get("m_segments")):
        if isinstance(seg, list) and seg and seg[0] == "novo" and seg[3]:
            proprio = _achata(seg[3]).get("m_revitElementId")
            if proprio is not None:
                break
    if proprio is None:
        for no in _vet(campos.get("m_nodes")):
            if isinstance(no, list) and no and no[0] == "novo" and no[3]:
                ids = _vet(_achata(no[3]).get("m_connectorIds"))
                if ids:
                    proprio = campo(ids[0], "m_id")
                    break
    n = inteiro(proprio)
    if n is None or n < 0:
        return None
    return _com_inteiro(proprio, BASE_DA_REDE.get(n, n))


# campos do 2023 montados a partir de outros (objetos inteiros): (classe, campo) -> f(campos origem, catalogo origem)
DERIVADOS_VALOR = {
    ("IndependentTag", "m_taggedEntitiesCell"): _etiquetados,
    ("IndependentTag", "m_leaderEndCondition"): _fim_do_chamador,
    ("MEPAnalyticalModelCell", "m_baseElementId"): _base_do_elemento,
}


def _org_navegador(campos, tipo):
    mapa = campos.get("m_currentBrOrgTypeToBrOrgMap")
    if isinstance(mapa, tuple) and mapa and mapa[0] == "vet":
        for it in mapa[1]:
            if inteiro(campo(it, "first")) == tipo:
                i = inteiro(campo(it, "second"))
                if i is not None:
                    return struct.pack("<i", i)
    return b"\xff\xff\xff\xff"

# listas de ids de onde saem os elementos removidos
LISTAS_DE_IDS = {"ElementParents"}

# listas cujos itens saem quando a categoria e nova
LISTAS_POR_CATEGORIA = {("CategoryTracking", "m_gstyleData"), ("ElementTracking", "m_elems"),
                        ("ElementTrackingData", "m_elems")}


def inteiro(v):
    """Valor inteiro de um campo (desce pelos objetos de um campo so, como ElementId)."""
    while isinstance(v, (tuple, list)) and v and v[0] == "obj":
        v = v[2][0][1]
    if isinstance(v, (bytes, bytearray)) and len(v) in (4, 8):
        return struct.unpack("<q" if len(v) == 8 else "<i", v)[0]
    return None


def campo(obj, nome):
    for nm, x in obj[2]:
        if nm == nome:
            return x
    return None


def texto_forge(v):
    """Texto de um ForgeTypeId (objeto com m_typeId)."""
    if not (isinstance(v, tuple) and v and v[0] == "obj"):
        return u""
    t = campo(v, "m_typeId")
    return t[1].decode("utf-16-le") if isinstance(t, tuple) and t and t[0] == "s" else u""


def grupo_id(v):
    """(id do grupo no 2023, texto normalizado) de um ForgeTypeId de grupo do 2024."""
    t = campo(v, "m_typeId") if v is not None else None
    txt = t[1].decode("utf-16-le") if t else u""
    # alguns grupos vem como autodesk.revit.group:<nome> (ex.: structuralSectionGeometry)
    if txt.startswith(u"autodesk.revit.group:"):
        txt = u"autodesk.parameter.group:" + txt[len(u"autodesk.revit.group:"):]
    return GRUPOS.get(txt, -1), txt


def texto(s):
    return ("s", s.encode("utf-16-le"))


class Regras(object):
    def __init__(self, principal=True):
        self.principal = principal  # documento principal (False = familia aninhada)
        self.removidos = set()      # ids de elementos que nao vao para o destino
        self.total_elementos = None
        self.totais = {}            # m_totalElements original -> novo (o geral e o de cada particao)
        self.desconhecidos = set()  # grupos de parametros sem equivalente conhecido
        self.n_elementos = None     # elementos que ficaram na tabela deste documento

    def filtra(self, classe, nome, itens):
        """Itens de um vetor que vao para o destino."""
        if (classe, nome) in LISTAS_POR_CATEGORIA:
            fica = []
            for it in itens:
                if inteiro(campo(it, "m_categoryId")) in CATEGORIAS_NOVAS:
                    g = campo(it, "m_gstyleId")
                    if g is not None:
                        self.removidos.add(inteiro(g))
                else:
                    fica.append(it)
            return fica
        if nome == "m_formatOptionsMap":
            # formatos de especificacao/unidade/simbolo que o 2023 nao conhece saem (referencia FUSATI: as 6
            # especificacoes de carbono massEquivalent* do 2027 sumiram do mapa)
            fica = []
            for it in itens:
                spec = texto_forge(campo(it, "first"))
                fo = campo(it, "second")
                un = texto_forge(campo(fo, "m_unitTypeId")) if fo else u""
                sb = texto_forge(campo(fo, "m_symbolTypeId")) if fo else u""
                if (spec and sem_versao(spec) not in SPECS_2024) or (un and sem_versao(un) not in UNIDADES_2024) \
                        or (sb and sem_versao(sb) not in SIMBOLOS_2024):
                    continue
                fica.append(it)
            return fica
        if nome == "m_categoryIds":
            return [it for it in itens if inteiro(it) not in CATEGORIAS_NOVAS]
        if (classe, nome) == ("UniqueElementsTracking", "m_elemIds"):
            for it in itens[N_UNICOS_2023:]:
                i = inteiro(it)
                if i is not None and i > 0:
                    self.removidos.add(i)
            return itens[:N_UNICOS_2023]
        if classe in LISTAS_DE_IDS and self.removidos:
            return [it for it in itens if inteiro(it) not in self.removidos]
        if (classe, nome) == ("ElementIdIndexPairSet", "m_data") and self.removidos:
            return [it for it in itens if inteiro(campo(it, "m_elementId")) not in self.removidos]
        if nome == "m_oaDrawFilters":
            # o 2023 tem um filtro de massa onde o 2024 deixa vazio (posicao 1 nas plantas/cortes, 2 em 3D)
            return [("novo_dst", "MassingDrawFilter") if it[0] == "nulo" else it for it in itens]
        if (classe, nome) == ("FamilyParamsOrderCell", "m_sortedParams"):
            # 2024 ordena pelo texto do grupo; 2023 pelo id numerico (crescente: -5000131 ... -1)
            return sorted(itens, key=lambda it: grupo_id(campo(it, "m_groupTypeId"))[0])
        if (classe, nome) == ("ElemTable", "m_elemArr"):
            fica = [it for it in itens if inteiro(campo(it, "m_id")) not in self.removidos]
            self.n_elementos = len(fica)
            return fica
        if (classe, nome) == ("ADocument", "m_storedByRevitBuild") and itens and self.principal:
            # as gravacoes de versoes mais novas que o 2023 saem e a do 2023 entra no fim (como faz a conversao de
            # referencia: [2020, 2020, 2024] -> [2020, 2020, 2023]; [2027, 2027] -> [2023]; [2016, 2021] -> + 2023)
            ult = ("obj", itens[-1][1], [("m_str", texto(HISTORICO_2023))])

            def ano(it):
                s = campo(it, "m_str")
                m = re.search(u"Revit (\\d{4})", s[1].decode("utf-16-le")) if s else None
                return int(m.group(1)) if m else 0
            return [it for it in itens if ano(it) <= 2023] + [ult]
        if (classe, nome) == ("DocumentHistory", "m_upgradeVersions"):
            return [it for it in itens if inteiro(it) is None or inteiro(it) <= VERSAO_SYNC_2023]
        return itens

    def troca(self, classe, nome, v):
        """Valor de um campo simples que muda por regra. Caso novo aqui: inclua tambem em troca_mexe."""
        if (classe, nome) in CAMPOS_DE_GRUPO:
            gid, txt = grupo_id(v)
            if txt not in GRUPOS:
                self.desconhecidos.add(txt)
            return ("int", gid)
        if (classe, nome) == ("DevBranchInfo", "m_syncVersion") and isinstance(v, bytes) and len(v) == 4 \
                and struct.unpack("<i", v)[0] > VERSAO_SYNC_2023:
            return struct.pack("<i", VERSAO_SYNC_2023)
        if (classe, nome) == ("DocumentStorageIndexImpl", "m_softwareVersion"):
            return texto(BUILD_2023)
        # m_totalElements da tabela de incrementos: tratado em Conversao.incrementos (depende da gravacao)
        return v
