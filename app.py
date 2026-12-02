import sys
import asyncio
import warnings

warnings.filterwarnings("ignore")

if sys.platform == 'win32':
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception:
        pass

import streamlit as st
import pandas as pd
import altair as alt
from supabase import create_client, Client
import streamlit.components.v1 as components
import hashlib
import re
import io
import os
import json
import datetime
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from typing import Tuple, Optional, List, Dict
import concurrent.futures
import urllib3
import uuid
import time
# =====================================================================
# BANCO DE DADOS E LOGICA DE SUBITENS DA NATUREZA DE DESPESA (ND)
# Baseado no Manual SIAFI / MCASP / Orcamento Federal
# =====================================================================
import re
import unicodedata
from typing import Dict, List, Tuple, Optional

def _normalizar_texto(texto: str) -> str:
    if not texto:
        return ""
    nfkd = unicodedata.normalize('NFKD', str(texto))
    sem_acento = "".join([c for c in nfkd if not unicodedata.combining(c)])
    limpo = re.sub(r'[^a-zA-Z0-9\s]', ' ', sem_acento.lower())
    return " ".join(limpo.split())

STOPWORDS_SUBITEM = {
    "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas", "para", "pra", "com",
    "sem", "por", "e", "ou", "o", "a", "os", "as", "um", "uma", "uns", "umas", "sob",
    "sobre", "item", "itens", "marca", "marcas", "tipo", "tipos", "modelo", "modelos",
    "unidade", "und", "un", "cx", "pct", "peca", "pecas", "kg", "mm", "cm", "m", "lt", "l", "ml",
    "cor", "tamanho", "padrao", "conf", "conforme", "especificacao", "edital", "objeto",
    "aquisicao", "fornecimento", "valor", "valores", "material", "materiais", "uso", "usos",
    "geral", "gerais", "outros", "outras", "outro", "outra", "artigo", "artigos", "produto",
    "produtos", "registra", "despesas", "despesa", "destinado", "destinados", "destinada",
    "destinadas", "diversos", "diversa", "diversas", "finalidade", "finalidades"
}

def extrair_palavras_chave(texto: str) -> List[str]:
    norm = _normalizar_texto(texto)
    return [p for p in norm.split() if len(p) >= 3 and p not in STOPWORDS_SUBITEM]

def extrair_codigo_subitem(opcao_texto: str) -> str:
    """Extrai os 2 dígitos do subitem a partir do texto formatado da opção."""
    if not opcao_texto:
        return ""
    m = re.search(r'\b(\d{2})\b', str(opcao_texto))
    return m.group(1) if m else ""

# =====================================================================
# BANCO DE DADOS OFICIAL DE SUBITENS COM FUNCAO SIAFI, PALAVRAS-CHAVE E EMENTAS
# =====================================================================
CATALOGO_SUBITENS: Dict[str, List[Dict]] = {   '339030': [   {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM COMBUSTIVEIS PARA MOTORES A COMBUSTAO INTERNA DE '
                                'VEICULOS RODOVIARIOS, TRATORES EM GERAL, EMBARCACOES DIVERSAS E GRUPOS GERADORES '
                                'ESTACIONADOS OU TRANSPORTAVEIS, E TODOS OS OLEOS LUBRIFICANTES DESTINADOS AOS '
                                'SISTEMAS HIDRAULICOS, HIDRAMATICOS, DE CAIXA DE TRANSMISSAO DE FORCA E GRAXAS '
                                'GRAFITADAS PARA ALTAS E BAIXAS TEMPERATURAS. ADITIVOS - ALCOOL HIDRATADO - FLUIDO '
                                'PARA AMORTECEDOR - FLUIDO PARA TRANSMISSAO HIDRAULICA - GASOLINA - GRAXAS - OLEO '
                                'DIESEL - OLEO PARA CARTER - OLEO PARA FREIO HIDRAULICO E OUTROS.',
                      'keywords': [   'combustivel',
                                      'gasolina',
                                      'diesel',
                                      'oleo diesel',
                                      'alcool hidratado',
                                      'etanol',
                                      'lubrificante',
                                      'oleo lubrificante',
                                      'graxa',
                                      'fluido freio',
                                      'oleo carter',
                                      'fluido transmissao',
                                      'fluido amortecedor',
                                      'aditivo radiador',
                                      'aditivo'],
                      'nd_completa': '33903001',
                      'nome': 'COMBUSTIVEIS E LUBRIFICANTES AUTOMOTIVOS',
                      'subitem': '01'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM COMBUSTIVEIS E LUBRIFICANTES DESTINADOS A QUALQUER '
                                'TIPO DE AERONAVE. ADITIVOS - GASOLINA - GRAXAS - OLEOS E FLUIDOS EM GERAL - QUEROSENE '
                                'E OUTROS.',
                      'keywords': ['aviacao', 'aeronave', 'querosene aviacao', 'gasolina aviacao', 'oleo aviacao'],
                      'nd_completa': '33903002',
                      'nome': 'COMBUSTIVEIS E LUBRIFICANTES DE AVIACAO',
                      'subitem': '02'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM COMBUSTIVEIS E LUBRIFICANTES PARA OUTRAS '
                                'FINALIDADES QUE NAO SE ENQUADRAM EM ITENS ANTERIORES. CARBURETO - CARVAO MINERAL - '
                                'CARVAO VEGETAL - LENHA - QUEROSENE COMUM - COMBUSTIVEIS E LUBRIFICANTES DE USO '
                                'FERROVIARIO E OUTROS.',
                      'keywords': [   'carbureto',
                                      'carvao mineral',
                                      'carvao vegetal',
                                      'lenha',
                                      'querosene comum',
                                      'ferroviario'],
                      'nd_completa': '33903003',
                      'nome': 'COMBUSTIVEIS E LUBRIF. P/ OUTRAS FINALIDADES',
                      'subitem': '03'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM GAS LIQUEFEITO DE PETROLEO (GLP), GAS DE COZINHA, '
                                'ACETILENO, OXIGENIO, NITROGENIO, HELIO, FREON, GAS CARBONICO, RECARGA DE EXTINTORES '
                                'DE INCENDIO E PO QUIMICO.',
                      'keywords': [   'gas',
                                      'glp',
                                      'gas liquefeito',
                                      'botijao',
                                      'gas de cozinha',
                                      'acetileno',
                                      'oxigenio',
                                      'nitrogenio',
                                      'helio',
                                      'argon',
                                      'freon',
                                      'gas carbico',
                                      'extintor',
                                      'recarga extintor',
                                      'po quimico'],
                      'nd_completa': '33903004',
                      'nome': 'GAS E OUTROS MATERIAIS ENGARRAFADOS',
                      'subitem': '04'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM ARTEFATOS EXPLOSIVOS E MUNICOES. BALAS, PROJETEIS, '
                                'CAPSULAS, ESTOPINS, ESPOLETAS, DINAMITES, GRANADAS, POLVORA E ARTIGOS PIROTECNICOS.',
                      'keywords': [   'municao',
                                      'bala',
                                      'projetil',
                                      'capsula',
                                      'estopim',
                                      'espoleta',
                                      'explosivo',
                                      'dinamite',
                                      'granada',
                                      'polvora',
                                      'fogos artificio',
                                      'artigo pirotecnico'],
                      'nd_completa': '33903005',
                      'nome': 'EXPLOSIVOS E MUNICOES',
                      'subitem': '05'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM ALIMENTOS PARA ANIMAIS. RACOES CANINAS, RACOES '
                                'EQUINAS, ALFAFA, ALPISTE, FARELO, FUBA, MILHO EM GRAO, SAL MINERAL E SUPLEMENTOS '
                                'ANIMAIS.',
                      'keywords': [   'racao',
                                      'racao canina',
                                      'racao equina',
                                      'alfafa',
                                      'alpiste',
                                      'capim',
                                      'farelo',
                                      'fuba',
                                      'milho grao',
                                      'sal mineral',
                                      'suplemento animal',
                                      'alimento animal'],
                      'nd_completa': '33903006',
                      'nome': 'ALIMENTOS PARA ANIMAIS',
                      'subitem': '06'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM GENEROS DE ALIMENTACAO. ACUCAR, ADOCANTE, AGUA '
                                'MINERAL, CAFE, CARNE, FRANGO, BOVINO, SUINO, PEIXE, CEREAL, ARROZ, FEIJAO, CHA, '
                                'CONDIMENTOS, FRUTAS, GELO, LEGUMES, REFRIGERANTES, SUCOS, TEMPEROS, VERDURAS, LEITE, '
                                'PAO, QUEIJO, MANTEIGA, BISCOITOS, BOLACHAS, FARINHA, MACARRAO, MASSA, OLEO DE SOJA, '
                                'VINAGRE, SAL E ALIMENTOS EM GERAL.',
                      'keywords': [   'acucar',
                                      'adocante',
                                      'agua mineral',
                                      'cafe',
                                      'carne',
                                      'frango',
                                      'bovino',
                                      'suino',
                                      'peixe',
                                      'cereal',
                                      'arroz',
                                      'feijao',
                                      'cha',
                                      'condimento',
                                      'fruta',
                                      'gelo',
                                      'legume',
                                      'refrigerante',
                                      'suco',
                                      'tempero',
                                      'verdura',
                                      'leite',
                                      'pao',
                                      'queijo',
                                      'manteiga',
                                      'biscoito',
                                      'bolacha',
                                      'farinha',
                                      'macarrao',
                                      'massa',
                                      'oleo soja',
                                      'vinagre',
                                      'sal',
                                      'molho',
                                      'achocolatado',
                                      'iogurte',
                                      'generos alimenticios',
                                      'alimento'],
                      'nd_completa': '33903007',
                      'nome': 'GENEROS DE ALIMENTACAO',
                      'subitem': '07'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM ANIMAIS PARA PESQUISA E ABATE. ITENS E EXEMPLOS: '
                                'COBAIA, CAMUNDONGO, RATO, PEIXE VIVO, ABELHA, BOI ABATE.',
                      'keywords': ['cobaia', 'camundongo', 'rato', 'peixe vivo', 'abelha', 'boi abate'],
                      'nd_completa': '33903008',
                      'nome': 'ANIMAIS PARA PESQUISA E ABATE',
                      'subitem': '08'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MEDICAMENTOS, REMEDIOS, DROGAS, SOROS FISIOLOGICOS, '
                                'VACINAS, FARMACOS, ANTIBIOTICOS, ANALGESICOS, ANTI-INFLAMATORIOS, ANTISEPTICOS E '
                                'POMADAS.',
                      'keywords': [   'medicamento',
                                      'remedio',
                                      'droga',
                                      'soro fisiologico',
                                      'vacina',
                                      'farmaco',
                                      'antibiotico',
                                      'analgesico',
                                      'antiinflamatorio',
                                      'antisseptico',
                                      'pomada'],
                      'nd_completa': '33903009',
                      'nome': 'MATERIAL FARMACOLOGICO',
                      'subitem': '09'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAIS PARA ATENDIMENTO DENTARIO. RESINAS, '
                                'AMALGAMAS, ANESTESICOS ODONTOLOGICOS, BROCAS DENTARIAS, AGULHAS GENGIVAIS, DENTES '
                                'ARTIFICIAIS, MOLDEIRAS E MATERIAIS ODONTOLOGICOS.',
                      'keywords': [   'odontologico',
                                      'dente',
                                      'dentista',
                                      'amalgama',
                                      'anestesico dental',
                                      'broca dental',
                                      'cimento odontologico',
                                      'espatula odontologica',
                                      'filme raio x dental',
                                      'sugador cirurgico'],
                      'nd_completa': '33903010',
                      'nome': 'MATERIAL ODONTOLOGICO',
                      'subitem': '10'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM PRODUTOS QUIMICOS PARA LABORATORIOS, ANALISES, '
                                'TRATAMENTO DE AGUA E PISCINAS. ACIDOS, BASES, REAGENTES, CLORO, SOLVENTES E '
                                'TAMPONADORES.',
                      'keywords': [   'quimico',
                                      'acido',
                                      'inseticida',
                                      'reagente quimico',
                                      'solvente',
                                      'sulfato',
                                      'cloreto',
                                      'hidroxido',
                                      'formol',
                                      'formicida',
                                      'raticida'],
                      'nd_completa': '33903011',
                      'nome': 'MATERIAL QUIMICO',
                      'subitem': '11'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL DE COUDELARIA OU DE USO ZOOTECNICO. ITENS '
                                'E EXEMPLOS: COUDELARIA, ARREAMETO, CABRESTO, FERRADURA, ESTRIBO, BRIDAO, ESPORA, '
                                'MANTA CAVALO, CINCHA, ADESTRAMENTO, COLEIRA CAO.',
                      'keywords': [   'coudelaria',
                                      'arreameto',
                                      'cabresto',
                                      'ferradura',
                                      'estribo',
                                      'bridao',
                                      'espora',
                                      'manta cavalo',
                                      'cincha',
                                      'adestramento',
                                      'coleira cao'],
                      'nd_completa': '33903012',
                      'nome': 'MATERIAL DE COUDELARIA OU DE USO ZOOTECNICO',
                      'subitem': '12'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL DE CACA E PESCA. ITENS E EXEMPLOS: PESCA, '
                                'ANZOL, REDE PESCA, ISCA, LINHA NYLON PESCA, MOLINETE, VARA PESCA, MERGULHO.',
                      'keywords': [   'pesca',
                                      'anzol',
                                      'rede pesca',
                                      'isca',
                                      'linha nylon pesca',
                                      'molinete',
                                      'vara pesca',
                                      'mergulho'],
                      'nd_completa': '33903013',
                      'nome': 'MATERIAL DE CACA E PESCA',
                      'subitem': '13'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAIS PARA EDUCACAO FISICA, TREINAMENTO E '
                                'PRATICA DE ESPORTES. BOLAS, REDES, CONES, TATAMES, COLETES, CRONOMETROS, TROFEUS, '
                                'MEDALHAS E ARTIGOS ESPORTIVOS.',
                      'keywords': [   'esportivo',
                                      'educativo',
                                      'bola',
                                      'bola futebol',
                                      'bola volei',
                                      'bola basquete',
                                      'apito',
                                      'chuteira',
                                      'tenis esporte',
                                      'quimono',
                                      'rede volei',
                                      'rede futebol',
                                      'raquete',
                                      'patins',
                                      'joelheira',
                                      'caneleira',
                                      'esteira yoga',
                                      'bone esporte',
                                      'trofeu',
                                      'medalha',
                                      'jogo educativo',
                                      'brinquedo',
                                      'tatame'],
                      'nd_completa': '33903014',
                      'nome': 'MATERIAL EDUCATIVO E ESPORTIVO',
                      'subitem': '14'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL P/ FESTIVIDADES E HOMENAGENS. ITENS E '
                                'EXEMPLOS: FESTIVIDADE, HOMENAGEM, ARRANJO FLORES, COROA FLORES, BUFFET, DOCES FESTA, '
                                'SALGADOS FESTA, PLACA COMEMORATIVA, DECORACAO EVENTO.',
                      'keywords': [   'festividade',
                                      'homenagem',
                                      'arranjo flores',
                                      'coroa flores',
                                      'buffet',
                                      'doces festa',
                                      'salgados festa',
                                      'placa comemorativa',
                                      'decoracao evento'],
                      'nd_completa': '33903015',
                      'nome': 'MATERIAL P/ FESTIVIDADES E HOMENAGENS',
                      'subitem': '15'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL DE ESCRITORIO E EXPEDIENTE EM GERAL. PAPEL '
                                'A4, SULFITE, CANETAS ESFEROGRAFICAS, LAPIS, BORRACHAS, CLIPS, GRAMPOS, GRAMPEADORES, '
                                'PERFURADORES, ENVELOPES, PASTAS, BLOCOS DE NOTAS, FITAS ADESIVAS, COLA, CORRETIVOS, '
                                'TESOURAS E ARTIGOS DE PAPELARIA.',
                      'keywords': [   'expediente',
                                      'papel',
                                      'papel a4',
                                      'sulfite',
                                      'resma',
                                      'caneta',
                                      'lapis',
                                      'borracha',
                                      'apontador',
                                      'caderno',
                                      'bloco',
                                      'bloco rascunho',
                                      'pasta',
                                      'pasta a-z',
                                      'pasta suspensa',
                                      'pasta aba',
                                      'pasta canaleta',
                                      'pasta plastico',
                                      'envelope',
                                      'clipe',
                                      'grampo',
                                      'grampeador',
                                      'extrator grampo',
                                      'perfurador',
                                      'fita adesiva',
                                      'durex',
                                      'fita crepe',
                                      'fita dupla face',
                                      'corretivo',
                                      'tesoura',
                                      'estilete',
                                      'regua',
                                      'carimbo',
                                      'almofada carimbo',
                                      'tinta carimbo',
                                      'cola bastao',
                                      'cola branca',
                                      'grafite',
                                      'lapiseira',
                                      'porta lapis',
                                      'organizador mesa',
                                      'envelope pardo',
                                      'etiqueta',
                                      'etiqueta adesiva',
                                      'marcador texto',
                                      'pincel atomico',
                                      'quadro branco',
                                      'apagador quadro',
                                      'post-it',
                                      'bloco adesivo'],
                      'nd_completa': '33903016',
                      'nome': 'MATERIAL DE EXPEDIENTE',
                      'subitem': '16'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SUPRIMENTOS DE INFORMATICA E PROCESSAMENTO DE '
                                'DADOS. CARTUCHOS DE TINTA, TONERS PARA IMPRESSORA, PENDRIVES, MIDIAS GRAVAVEIS, '
                                'FITAS, ETIQUETAS, CABOS USB, FILTROS DE LINHA E COMPONENTES DE CONSUMO DE TIC.',
                      'keywords': [   'toner',
                                      'cartucho',
                                      'cartucho tinta',
                                      'tinta impressora',
                                      'fita impressora',
                                      'mouse',
                                      'mouse pad',
                                      'teclado',
                                      'pendrive',
                                      'pen drive',
                                      'cabo rede',
                                      'cabo patch',
                                      'rj45',
                                      'conector rj',
                                      'filtro linha',
                                      'cd',
                                      'dvd',
                                      'midia',
                                      'pilha recarregavel'],
                      'nd_completa': '33903017',
                      'nome': 'MATERIAL DE TIC - MATERIAL DE CONSUMO',
                      'subitem': '17'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAIS E MEDICAMENTOS P/ USO VETERINARIO. ITENS '
                                'E EXEMPLOS: VETERINARIO, MEDICAMENTO VETERINARIO, VACINA VETERINARIA, VERMIFUGO, '
                                'ANTIPARASITARIO.',
                      'keywords': [   'veterinario',
                                      'medicamento veterinario',
                                      'vacina veterinaria',
                                      'vermifugo',
                                      'antiparasitario'],
                      'nd_completa': '33903018',
                      'nome': 'MATERIAIS E MEDICAMENTOS P/ USO VETERINARIO',
                      'subitem': '18'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAIS DE EMBALAGEM, EMPACOTAMENTO E LACRACAO. '
                                'CAIXAS DE PAPELAO, SACOS PLASTICOS, FITAS ADESIVAS, PLASTICO BOLHA, CORDOES, '
                                'BARBANTES, FITAS GOMADAS E LACRES.',
                      'keywords': [   'embalagem',
                                      'acondicionamento',
                                      'caixa papelao',
                                      'caixa plastica',
                                      'isopor',
                                      'caixa isopor',
                                      'papel bolha',
                                      'plastico bolha',
                                      'filme stretch',
                                      'fitilho',
                                      'fita gomada',
                                      'arame',
                                      'barbante',
                                      'saco plastico',
                                      'sacola',
                                      'corda amarracao'],
                      'nd_completa': '33903019',
                      'nome': 'MATERIAL DE ACONDICIONAMENTO E EMBALAGEM',
                      'subitem': '19'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM ROUPARIA DE CONSUMO PARA ALOJAMENTOS E HOTÉIS DE '
                                'TRANSITO. LENCOIS, FRONHAS, COBERTORES, COLCHAS, TOALHAS DE BANHO, TOALHAS DE ROSTO, '
                                'TOALHAS DE MESA E TRAVESSEIROS.',
                      'keywords': [   'cama',
                                      'mesa e banho',
                                      'lencol',
                                      'fronha',
                                      'cobertor',
                                      'colcha',
                                      'travesseiro',
                                      'toalha banho',
                                      'toalha rosto',
                                      'toalha mesa',
                                      'guardanapo tecido',
                                      'capa colchao'],
                      'nd_completa': '33903020',
                      'nome': 'MATERIAL DE CAMA, MESA E BANHO',
                      'subitem': '20'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM UTENSILIOS E ARTIGOS DESCARTAVEIS OU DE CONSUMO '
                                'PARA COPA E COZINHA. COPOS DESCARTAVEIS, PRATOS, TALHERES, GUARDANAPOS, PANELAS, '
                                'BACIAS, JARRAS, GARRAFAS TERMICAS, ESPONJAS E ARTIGOS CULINARIOS.',
                      'keywords': [   'copa',
                                      'cozinha',
                                      'copo',
                                      'copo descartavel',
                                      'prato',
                                      'prato descartavel',
                                      'talher',
                                      'garfo',
                                      'faca',
                                      'colher',
                                      'xicara',
                                      'pires',
                                      'garrafa termica',
                                      'bule',
                                      'panela',
                                      'frigideira',
                                      'assadeira',
                                      'bandeja',
                                      'filme aluminio',
                                      'papel aluminio',
                                      'filme pvc',
                                      'coador cafe',
                                      'filtro cafe',
                                      'pano prato',
                                      'pano copa',
                                      'tigela',
                                      'refratario',
                                      'abridor lata',
                                      'concha cozinha',
                                      'escumadeira'],
                      'nd_completa': '33903021',
                      'nome': 'MATERIAL DE COPA E COZINHA',
                      'subitem': '21'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM PRODUTOS E MATERIAIS DE LIMPEZA E HIGIENE. AGUA '
                                'SANITARIA, DESINFETANTE, SABAO EM PO, SABAO EM BARRA, DETERGENTE, AMACIANTE, CERA, '
                                'DESENGORDURANTE, VASSOURAS, RODOS, PANOS DE CHAO, BALDES, PAPEL HIGIENICO, SABONETE E '
                                'ALCOOL 70%.',
                      'keywords': [   'limpeza',
                                      'higienizacao',
                                      'sabao',
                                      'sabao po',
                                      'sabao barra',
                                      'sabonete',
                                      'sabonete liquido',
                                      'detergente',
                                      'desinfetante',
                                      'agua sanitaria',
                                      'cloro',
                                      'alcool',
                                      'alcool 70',
                                      'alcool em gel',
                                      'vassoura',
                                      'rodo',
                                      'pa lixo',
                                      'saco lixo',
                                      'saco para lixo',
                                      'palha aco',
                                      'bombril',
                                      'esponja',
                                      'esponja dupla face',
                                      'pano chao',
                                      'pano limpeza',
                                      'flanela',
                                      'papel higienico',
                                      'papel toalha',
                                      'toalha papel',
                                      'creme dental',
                                      'pasta dente',
                                      'escova dente',
                                      'lustra moveis',
                                      'multiuso',
                                      'limpa vidro',
                                      'cera',
                                      'desodorizador',
                                      'aromatizador',
                                      'odorizador',
                                      'soda caustica'],
                      'nd_completa': '33903022',
                      'nome': 'MATERIAL DE LIMPEZA E PROD. DE HIGIENIZACAO',
                      'subitem': '22'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM FARDAMENTOS, UNIFORMES MILITARES, ROUPAS CIVIS, '
                                'TECIDOS E AVIAMENTOS. FARDAS, CAMISAS, CALCAS, GANDOLAS, COBERTURAS, BONES, BOINAS, '
                                'GORROS, MEIAS, BOTOES, ZIPERES, LINHAS E VELCROS.',
                      'keywords': [   'uniforme',
                                      'farda',
                                      'fardamento',
                                      'gandola',
                                      'camuflado',
                                      'tecido',
                                      'costura',
                                      'linha costura',
                                      'ziper',
                                      'botao',
                                      'cadarco',
                                      'elastico',
                                      'camisa',
                                      'camiseta',
                                      'calca',
                                      'agasalho',
                                      'avental',
                                      'chapeu',
                                      'bone farda',
                                      'boina',
                                      'cinto',
                                      'gavata',
                                      'meia',
                                      'coturno',
                                      'bota militar',
                                      'sapato militar'],
                      'nd_completa': '33903023',
                      'nome': 'UNIFORMES, TECIDOS E AVIAMENTOS',
                      'subitem': '23'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAIS DE CONSTRUCAO CIVIL E MANUTENCAO PREDIAL '
                                'DE IMOVEIS. CIMENTO, AREIA, BRITA, TIJOLOS, TINTAS, SELADORES, VERNIZES, SOLVENTES, '
                                'CAL, PISOS, AZULEJOS, TELHAS, PORTAS, FECHADURAS, TORNEIRAS, TUBOS E CONEXOES DE PVC '
                                'E VALVULAS.',
                      'keywords': [   'manutencao imovel',
                                      'construcao',
                                      'construcao civil',
                                      'vergalhao',
                                      'armacao',
                                      'concreto',
                                      'ferro',
                                      'aco',
                                      'alvenaria',
                                      'estrutura',
                                      'viga',
                                      'coluna',
                                      'trelica',
                                      'cimento',
                                      'areia',
                                      'brita',
                                      'cal',
                                      'tijolo',
                                      'telha',
                                      'tinta',
                                      'tinta acrilica',
                                      'tinta latex',
                                      'esmalte sintetico',
                                      'verniz',
                                      'massa corrida',
                                      'selador',
                                      'trincha',
                                      'pincel',
                                      'rolo la',
                                      'rolo pintura',
                                      'lixa massa',
                                      'lixa ferro',
                                      'tubo pvc',
                                      'cano pvc',
                                      'conexao pvc',
                                      'joelho pvc',
                                      'curva pvc',
                                      'luva pvc',
                                      'registro',
                                      'valvula descarga',
                                      'sifao',
                                      'torneira',
                                      'piso',
                                      'ceramica',
                                      'azulejo',
                                      'argamassa',
                                      'rejunte',
                                      'porta',
                                      'fechadura',
                                      'dobradica',
                                      'parafuso',
                                      'bucha',
                                      'prego',
                                      'arame liso',
                                      'arame farpado',
                                      'impermeabilizante',
                                      'vidro',
                                      'silicone'],
                      'nd_completa': '33903024',
                      'nome': 'MATERIAL P/ MANUT.DE BENS IMOVEIS/INSTALACOES',
                      'subitem': '24'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM PECAS, COMPONENTES E INSUMOS PARA REPARO DE MOVEIS, '
                                'ELETRODOMESTICOS E MAQUINAS EM GERAL. PARAFUSOS, PORCAS, ARRUELAS, DOBRADICAS, '
                                'CORREDICAS, PUXADORES, RODINHAS, RESISTENCIAS E BORRACHAS DE VEDACAO.',
                      'keywords': [   'peca reposicao movel',
                                      'cilindro maquina',
                                      'peca compressor',
                                      'mola movel',
                                      'rodizio cadeira'],
                      'nd_completa': '33903025',
                      'nome': 'MATERIAL P/ MANUTENCAO DE BENS MOVEIS',
                      'subitem': '25'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM COMPONENTES, FIOS E MATERIAIS PARA INSTALACOES '
                                'ELETRICAS E ELETRONICAS. LAMPADAS LED, REATORES, DISJUNTORES, FIOS E CABOS ELETRICOS, '
                                'TOMADAS, INTERRUPTORES, FITAS ISOLANTES, FUSIVEIS, SENSORES, CONDULETES E CANALETAS.',
                      'keywords': [   'eletrico',
                                      'lampada',
                                      'lampada led',
                                      'luminaria',
                                      'painel led',
                                      'refletor led',
                                      'disjuntor',
                                      'fio',
                                      'fio eletrico',
                                      'cabo flexivel',
                                      'cabo eletrico',
                                      'tomada',
                                      'interruptor',
                                      'espelho tomada',
                                      'placa cega',
                                      'fita isolante',
                                      'reator',
                                      'sensor presenca',
                                      'canaleta',
                                      'fusivel',
                                      'benjamim',
                                      'adaptador tomada',
                                      'bocal',
                                      'soquete',
                                      'calha eletrica',
                                      'chave teste',
                                      'conector eletrico'],
                      'nd_completa': '33903026',
                      'nome': 'MATERIAL ELETRICO E ELETRONICO',
                      'subitem': '26'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL DE MANOBRA E PATRULHAMENTO. ITENS E '
                                'EXEMPLOS: MANOBRA, PATRULHAMENTO, BINOCULO, CANTIL, MARMITA MILITAR, LANTERNA '
                                'MILITAR, MOCHILA MILITAR, SACO DORMIR, FLAMULA, PIQUETE, CARTA NAUTICA.',
                      'keywords': [   'manobra',
                                      'patrulhamento',
                                      'binoculo',
                                      'cantil',
                                      'marmita militar',
                                      'lanterna militar',
                                      'mochila militar',
                                      'saco dormir',
                                      'flamula',
                                      'piquete',
                                      'carta nautica'],
                      'nd_completa': '33903027',
                      'nome': 'MATERIAL DE MANOBRA E PATRULHAMENTO',
                      'subitem': '27'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE PROTECAO INDIVIDUAL (EPI) E '
                                'SEGURANCA. CAPACETES DE PROTECAO, LUVAS DE VAQUETA OU LATEX, OCULOS DE PROTECAO, '
                                'MASCARAS RESPIRATORIAS, PROTETORES AURICULARES, BOTAS DE BORRACHA E CINTOS DE '
                                'SEGURANCA.',
                      'keywords': [   'epi',
                                      'protecao',
                                      'seguranca',
                                      'capacete',
                                      'oculos protecao',
                                      'luva protecao',
                                      'luva vaqueta',
                                      'luva pigmentada',
                                      'bota borracha',
                                      'bota pvc',
                                      'mascara protecao',
                                      'protetor auricular',
                                      'abafador',
                                      'cinto seguranca',
                                      'trava quedas',
                                      'cadeado',
                                      'lona',
                                      'capa chuva',
                                      'colete reflexivo'],
                      'nd_completa': '33903028',
                      'nome': 'MATERIAL DE PROTECAO E SEGURANCA',
                      'subitem': '28'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL P/ AUDIO, VIDEO E FOTO. ITENS E EXEMPLOS: '
                                'AUDIO, VIDEO, FOTO, FILME FOTO, PAPEL FOTOGRAFICO, PILHA AUDIO, MOLDURA.',
                      'keywords': [   'audio',
                                      'video',
                                      'foto',
                                      'filme foto',
                                      'papel fotografico',
                                      'pilha audio',
                                      'moldura'],
                      'nd_completa': '33903029',
                      'nome': 'MATERIAL P/ AUDIO, VIDEO E FOTO',
                      'subitem': '29'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAIS E INSUMOS PARA TELECOMUNICACOES E RADIOS. '
                                'ANTENAS, CABOS COAXIAIS, CONECTORES, HEADSETS, BATERIAS DE RADIO TRANSMISSOR E '
                                'ACESSORIOS DE COMUNICACAO.',
                      'keywords': [   'comunicacao',
                                      'antena radio',
                                      'conector bnc',
                                      'circuito impresso',
                                      'fio telefonico'],
                      'nd_completa': '33903030',
                      'nome': 'MATERIAL PARA COMUNICACOES',
                      'subitem': '30'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAIS PARA JARDINAGEM E AGRICULTURA. SEMENTES, '
                                'MUDAS, ADUBOS, FERTILIZANTES, DEFENSIVOS AGRICOLAS, TERRA VEGETAL E VASOS.',
                      'keywords': [   'semente',
                                      'muda',
                                      'planta',
                                      'adubo',
                                      'fertilizante',
                                      'terra vegetal',
                                      'substrato',
                                      'jardinagem'],
                      'nd_completa': '33903031',
                      'nome': 'SEMENTES, MUDAS DE PLANTAS E INSUMOS',
                      'subitem': '31'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL LABORATORIAL. ITENS E EXEMPLOS: '
                                'LABORATORIO, LABORATORIAL, TUBO ENSAIO, BEQUER, PIPETA, PROVETA, LAMINA MICROSCOPIO, '
                                'PLACA PETRI, VIDRARIA LABORATORIO.',
                      'keywords': [   'laboratorio',
                                      'laboratorial',
                                      'tubo ensaio',
                                      'bequer',
                                      'pipeta',
                                      'proveta',
                                      'lamina microscopio',
                                      'placa petri',
                                      'vidraria laboratorio'],
                      'nd_completa': '33903035',
                      'nome': 'MATERIAL LABORATORIAL',
                      'subitem': '35'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL HOSPITALAR. ITENS E EXEMPLOS: HOSPITALAR, '
                                'SAUDE, AGULHA, SERINGA, GAZE, COMPRESSA, ESPARADRAPO, ALGODAO, FIO SUTURA, CATETER, '
                                'LUVA PROCEDIMENTO, LUVA CIRURGICA, LAMINA BISTURI, TERMOMETRO CLINICO, MASCARA '
                                'DESCARTAVEL.',
                      'keywords': [   'hospitalar',
                                      'saude',
                                      'agulha',
                                      'seringa',
                                      'gaze',
                                      'compressa',
                                      'esparadrapo',
                                      'algodao',
                                      'fio sutura',
                                      'cateter',
                                      'luva procedimento',
                                      'luva cirurgica',
                                      'lamina bisturi',
                                      'termometro clinico',
                                      'mascara descartavel'],
                      'nd_completa': '33903036',
                      'nome': 'MATERIAL HOSPITALAR',
                      'subitem': '36'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SOBRESSALENTES E PECAS EXCLUSIVAS PARA ARMAS E '
                                'ARMAMENTOS. PERCURSORES, MOLAS DE RECUO, CARREGADORES, EXTRATORES, CANOS DE REPOSICAO '
                                'E OLEO PARA ARMAS.',
                      'keywords': [   'sobressalente armamento',
                                      'peca fuzil',
                                      'peca pistola',
                                      'carregador fuzil',
                                      'mola armamento'],
                      'nd_completa': '33903037',
                      'nome': 'SOBRESSALENTES DE ARMAMENTO',
                      'subitem': '37'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM PECAS, PNEUS E COMPONENTES PARA CONSERTO E '
                                'MANUTENCAO DE VEICULOS E VIATURAS AUTOMOTORAS. PNEUS, CAMARAS DE AR, FILTROS DE OLEO, '
                                'FILTROS DE AR, FILTROS DE COMBUSTIVEL, PASTILHAS DE FREIO, DISCOS DE FREIO, '
                                'AMORTECEDORES, BATERIAS AUTOMOTIVAS, VELAS DE IGNICAO, CORREIAS, JUNTAS, FAROIS E '
                                'LANTERNAS.',
                      'keywords': [   'veiculo',
                                      'viatura',
                                      'automotivo',
                                      'pneu',
                                      'camara ar',
                                      'bateria veiculo',
                                      'bateria automotiva',
                                      'amortecedor',
                                      'pastilha freio',
                                      'disco freio',
                                      'filtro oleo',
                                      'filtro ar',
                                      'filtro combustivel',
                                      'palheta parabrisa',
                                      'vela ignicao',
                                      'correia dentada',
                                      'lampada automotiva',
                                      'farol veiculo'],
                      'nd_completa': '33903039',
                      'nome': 'MATERIAL P/ MANUTENCAO DE VEICULOS',
                      'subitem': '39'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM FERRAMENTAS MANUAIS E DE DESGASTE RAPIDO. ALICATES, '
                                'CHAVES DE FENDA, CHAVES PHILIPS, CHAVES DE BOCA, MARTELOS, SERRAS, BROCAS, DISCOS DE '
                                'CORTE E DESBASTE, LIXAS E ESCOVAS DE ACO.',
                      'keywords': [   'ferramenta',
                                      'alicate',
                                      'chave fenda',
                                      'chave philips',
                                      'chave combinada',
                                      'chave biela',
                                      'chave inglesa',
                                      'martelo',
                                      'marreta',
                                      'serrote',
                                      'arco serra',
                                      'lamina serra',
                                      'trena',
                                      'nivel',
                                      'lima',
                                      'torques',
                                      'pa',
                                      'enxada',
                                      'picareta',
                                      'machado',
                                      'foice',
                                      'ferro solda'],
                      'nd_completa': '33903042',
                      'nome': 'FERRAMENTAS',
                      'subitem': '42'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM PLACAS DE SINALIZACAO, CAVALETES, FITAS ZEBRADAS, '
                                'CONES DE TRANSITO, ADESIVOS REFLETIVOS E MATERIAIS DE SINALIZACAO VISUAL.',
                      'keywords': [   'sinalizacao',
                                      'placa sinalizacao',
                                      'cone transito',
                                      'fita zebrada',
                                      'cracha',
                                      'cordao cracha'],
                      'nd_completa': '33903044',
                      'nome': 'MATERIAL DE SINALIZACAO VISUAL E OUTROS',
                      'subitem': '44'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM BANDEIRAS, FLAMULAS E INSIGNIAS. ITENS E EXEMPLOS: '
                                'BANDEIRA, BANDEIRA BRASIL, FLAMULA, INSIGNIA, BRASAO.',
                      'keywords': ['bandeira', 'bandeira brasil', 'flamula', 'insignia', 'brasao'],
                      'nd_completa': '33903050',
                      'nome': 'BANDEIRAS, FLAMULAS E INSIGNIAS',
                      'subitem': '50'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MATERIAL PARA DIVULGACAO. ITENS E EXEMPLOS: BANNER, '
                                'FAIXA DIVULGACAO, CARTAZ, PAINEL INFORMATIVO.',
                      'keywords': ['banner', 'faixa divulgacao', 'cartaz', 'painel informativo'],
                      'nd_completa': '33903059',
                      'nome': 'MATERIAL PARA DIVULGACAO',
                      'subitem': '59'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM OUTROS MATERIAIS DE CONSUMO QUE NAO POSSUEM '
                                'CLASSIFICACAO ESPECIFICA NOS ITENS ANTERIORES.',
                      'keywords': ['outro material consumo', 'consumo diverso'],
                      'nd_completa': '33903099',
                      'nome': 'OUTROS MATERIAIS DE CONSUMO',
                      'subitem': '99'}],
    '339039': [   {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM ASSINATURAS DE PERIODICOS E ANUIDADES. ITENS E '
                                'EXEMPLOS: ASSINATURA JORNAL, ASSINATURA REVISTA, TV CABO, ANUIDADE.',
                      'keywords': ['assinatura jornal', 'assinatura revista', 'tv cabo', 'anuidade'],
                      'nd_completa': '33903901',
                      'nome': 'ASSINATURAS DE PERIODICOS E ANUIDADES',
                      'subitem': '01'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS GRAFICOS, IMPRESSAO, REPROGRAFIA, '
                                'PLOTAGEM, ENCADERNACAO E COPIAS.',
                      'keywords': [   'servico advocacia',
                                      'servico engenharia',
                                      'servico arquitetura',
                                      'servico contabilidade',
                                      'laudo pericial'],
                      'nd_completa': '33903905',
                      'nome': 'SERVICOS TECNICOS PROFISSIONAIS',
                      'subitem': '05'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MANUTENCAO DE SOFTWARE. ITENS E EXEMPLOS: '
                                'MANUTENCAO SOFTWARE, SUPORTE SOFTWARE, SUSTENTACAO SOFTWARE.',
                      'keywords': ['manutencao software', 'suporte software', 'sustentacao software'],
                      'nd_completa': '33903908',
                      'nome': 'MANUTENCAO DE SOFTWARE',
                      'subitem': '08'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM LOCACAO DE MAQUINAS E EQUIPAMENTOS. ITENS E '
                                'EXEMPLOS: LOCACAO MAQUINA, ALUGUEL GERADOR, ALUGUEL MAQUINA, ALUGUEL EQUIPAMENTO.',
                      'keywords': ['locacao maquina', 'aluguel gerador', 'aluguel maquina', 'aluguel equipamento'],
                      'nd_completa': '33903912',
                      'nome': 'LOCACAO DE MAQUINAS E EQUIPAMENTOS',
                      'subitem': '12'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS DE MANUTENCAO E CONSERVACAO PREDIAL E DE '
                                'BENS IMOVEIS. PINTURA, REPAROS ELETRICOS, HIDRAULICOS, ALVENARIA E REFORMAS.',
                      'keywords': [   'servico reforma',
                                      'pintura predial',
                                      'servico pedreiro',
                                      'manutencao eletrica predial',
                                      'manutencao hidraulica predial',
                                      'conserto telhado',
                                      'limpeza fossa',
                                      'manutencao elevador'],
                      'nd_completa': '33903916',
                      'nome': 'MANUTENCAO E CONSERV. DE BENS IMOVEIS',
                      'subitem': '16'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS DE MANUTENCAO E CONSERVACAO DE MAQUINAS E '
                                'EQUIPAMENTOS INDUSTRIAIS OU DE OFICINA.',
                      'keywords': [   'conserto maquina',
                                      'manutencao ar condicionado',
                                      'instalacao ar condicionado',
                                      'manutencao gerador',
                                      'revisao equipamento',
                                      'calibracao balanca'],
                      'nd_completa': '33903917',
                      'nome': 'MANUT. E CONSERV. DE MAQUINAS E EQUIPAMENTOS',
                      'subitem': '17'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS DE MANUTENCAO E CONSERVACAO DE VEICULOS E '
                                'VIATURAS. MECANICA, ELETRICA AUTOMOTIVA, LATARIA, PINTURA, ALINHAMENTO E '
                                'BALANCEAMENTO.',
                      'keywords': [   'manutencao viatura',
                                      'manutencao veiculo',
                                      'revisao veicular',
                                      'revisao viatura',
                                      'funilaria',
                                      'lanternagem',
                                      'pintura veiculo',
                                      'mecanica veiculo',
                                      'mecanica viatura',
                                      'viatura',
                                      'veiculo',
                                      'alinhamento balanceamento',
                                      'troca pneus servico',
                                      'eletrica automotiva'],
                      'nd_completa': '33903919',
                      'nome': 'MANUTENCAO E CONSERV. DE VEICULOS',
                      'subitem': '19'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS DE MANUTENCAO DE MOVEIS, ESTOFADOS, '
                                'CADEIRAS E BENS MOVEIS.',
                      'keywords': ['reforma cadeira', 'estofamento', 'conserto movel', 'reforma estofado'],
                      'nd_completa': '33903920',
                      'nome': 'MANUT.E CONS.DE B.MOVEIS DE OUTRAS NATUREZAS',
                      'subitem': '20'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM FORNECIMENTO DE ALIMENTACAO PREPARADA, BUFFET, '
                                'REFEICOES COLETIVAS E LANCHES.',
                      'keywords': ['fornecimento alimentacao', 'refeicao pronta', 'buffet', 'coffee break', 'lanche'],
                      'nd_completa': '33903941',
                      'nome': 'FORNECIMENTO DE ALIMENTACAO',
                      'subitem': '41'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICO DE SELECAO E TREINAMENTO. ITENS E EXEMPLOS: '
                                'CURSO, TREINAMENTO, CAPACITACAO, PALESTRA, SEMINARIO, WORKSHOP.',
                      'keywords': ['curso', 'treinamento', 'capacitacao', 'palestra', 'seminario', 'workshop'],
                      'nd_completa': '33903948',
                      'nome': 'SERVICO DE SELECAO E TREINAMENTO',
                      'subitem': '48'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS DE TELECOMUNICACOES. ITENS E EXEMPLOS: '
                                'TELEFONIA, TELEFONIA CELULAR, TELEFONIA FIXA, LINK INTERNET.',
                      'keywords': ['telefonia', 'telefonia celular', 'telefonia fixa', 'link internet'],
                      'nd_completa': '33903958',
                      'nome': 'SERVICOS DE TELECOMUNICACOES',
                      'subitem': '58'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS GRAFICOS E EDITORIAIS. ITENS E EXEMPLOS: '
                                'SERVICO GRAFICO, IMPRESSAO BANNER, IMPRESSAO FOLDER, ENCADERNACAO, CONFECCAO CRACHA.',
                      'keywords': [   'servico grafico',
                                      'impressao banner',
                                      'impressao folder',
                                      'encadernacao',
                                      'confeccao cracha'],
                      'nd_completa': '33903963',
                      'nome': 'SERVICOS GRAFICOS E EDITORIAIS',
                      'subitem': '63'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM CONFECCAO DE UNIFORMES, BANDEIRAS E FLAMULAS. ITENS '
                                'E EXEMPLOS: CONFECCAO UNIFORME, CONFECCAO FARDA, BORDADO, CONFECCAO BANDEIRA.',
                      'keywords': ['confeccao uniforme', 'confeccao farda', 'bordado', 'confeccao bandeira'],
                      'nd_completa': '33903970',
                      'nome': 'CONFECCAO DE UNIFORMES, BANDEIRAS E FLAMULAS',
                      'subitem': '70'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM FRETES E TRANSPORTES DE ENCOMENDAS. ITENS E '
                                'EXEMPLOS: FRETE, TRANSPORTE ENCOMENDA, CARRETO, MUDANCA, TRANSPORTADORA.',
                      'keywords': ['frete', 'transporte encomenda', 'carreto', 'mudanca', 'transportadora'],
                      'nd_completa': '33903974',
                      'nome': 'FRETES E TRANSPORTES DE ENCOMENDAS',
                      'subitem': '74'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM VIGILANCIA OSTENSIVA/MONITORADA/RASTREAMENTO. ITENS '
                                'E EXEMPLOS: VIGILANCIA, SEGURANCA ARMADA, MONITORAMENTO ALARME, RASTREAMENTO '
                                'VEICULAR.',
                      'keywords': ['vigilancia', 'seguranca armada', 'monitoramento alarme', 'rastreamento veicular'],
                      'nd_completa': '33903977',
                      'nome': 'VIGILANCIA OSTENSIVA/MONITORADA/RASTREAMENTO',
                      'subitem': '77'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS DE LIMPEZA, CONSERVACAO E HIGIENIZACAO COM '
                                'FORNECIMENTO DE MAO DE OBRA.',
                      'keywords': [   'servico limpeza',
                                      'asseio e conservacao',
                                      'dedetizacao',
                                      'desinsetizacao',
                                      'desratizacao',
                                      'coleta lixo',
                                      'lavagem veiculo'],
                      'nd_completa': '33903978',
                      'nome': 'LIMPEZA E CONSERVACAO',
                      'subitem': '78'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM SERVICOS DE VIGILANCIA OSTENSIVA, SEGURANCA PRIVADA '
                                'E MONITORAMENTO ELETRONICO.',
                      'keywords': [   'apoio administrativo',
                                      'recepcionista',
                                      'portaria',
                                      'copeiragem',
                                      'jardinagem servico',
                                      'motorista terceirizado'],
                      'nd_completa': '33903979',
                      'nome': 'SERV. DE APOIO ADMIN., TECNICO E OPERACIONAL',
                      'subitem': '79'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM HOSPEDAGENS. ITENS E EXEMPLOS: HOSPEDAGEM, HOTEL, '
                                'DIARIA HOTEL, POUSADA.',
                      'keywords': ['hospedagem', 'hotel', 'diaria hotel', 'pousada'],
                      'nd_completa': '33903980',
                      'nome': 'HOSPEDAGENS',
                      'subitem': '80'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MANUT.CONS.EQUIP. DE PROCESSAMENTO DE DADOS. ITENS '
                                'E EXEMPLOS: MANUTENCAO COMPUTADOR, MANUTENCAO IMPRESSORA, MANUTENCAO SERVIDOR, REPARO '
                                'PLACA MAE.',
                      'keywords': [   'manutencao computador',
                                      'manutencao impressora',
                                      'manutencao servidor',
                                      'reparo placa mae'],
                      'nd_completa': '33903995',
                      'nome': 'MANUT.CONS.EQUIP. DE PROCESSAMENTO DE DADOS',
                      'subitem': '95'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM OUTROS SERVICOS DE TERCEIROS - PESSOA JURIDICA.',
                      'keywords': ['outro servico terceiro', 'servico pessoa juridica'],
                      'nd_completa': '33903999',
                      'nome': 'OUTROS SERVICOS DE TERCEIROS-PESSOA JURIDICA',
                      'subitem': '99'}],
    '449052': [   {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM ARMAS DE FOGO E ARMAMENTOS DE CARATER PERMANENTE. '
                                'FUZIS, PISTOLAS, METRALHADORAS, CANHOES E CARABINAS.',
                      'keywords': [   'medicao',
                                      'balanca',
                                      'balanca digital',
                                      'bussola',
                                      'cronometro',
                                      'gps',
                                      'navegador gps',
                                      'paquimetro digital',
                                      'osciloscopio',
                                      'multimetro',
                                      'amperimetro'],
                      'nd_completa': '44905204',
                      'nome': 'APARELHOS DE MEDICAO E ORIENTACAO',
                      'subitem': '04'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM APARELHOS E EQUIPAMENTOS PERMANENTES DE '
                                'COMUNICACAO. RADIOS TRANSCEPTORES, ESTACOES DE RADIO, ANTENAS FIXAS E REPETIDORAS.',
                      'keywords': [   'comunicacao',
                                      'radio amador',
                                      'radio comunicador',
                                      'transmissor',
                                      'receptor',
                                      'pabx',
                                      'interfone',
                                      'central telefonica'],
                      'nd_completa': '44905206',
                      'nome': 'APARELHOS E EQUIPAMENTOS DE COMUNICACAO',
                      'subitem': '06'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM APARELHOS DE MEDICAO E ORIENTACAO. GPS, BUSSOLAS, '
                                'TEODOLITOS, MULTIMETROS, TRENAS A LASER E BALANCAS.',
                      'keywords': [   'aparelho medico',
                                      'raio x',
                                      'cadeira dentista',
                                      'maca hospitalar',
                                      'autoclave',
                                      'estufa hospitalar',
                                      'desfibrilador',
                                      'microscopio',
                                      'esfigmomanometro pedestal'],
                      'nd_completa': '44905208',
                      'nome': 'APAR.EQUIP.UTENS.MED.,ODONT,LABOR.HOSPIT.',
                      'subitem': '08'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM APARELHOS E EQUIP. P/ ESPORTES E DIVERSOES. ITENS E '
                                'EXEMPLOS: APARELHO ESPORTE, BICICLETA ERGOMETRICA, ESTEIRA ERGOMETRICA, MESA TENIS, '
                                'MESA PING PONG, HALTERES PERMANENTE, TRAVE FUTEBOL, TABELA BASQUETE.',
                      'keywords': [   'aparelho esporte',
                                      'bicicleta ergometrica',
                                      'esteira ergometrica',
                                      'mesa tenis',
                                      'mesa ping pong',
                                      'halteres permanente',
                                      'trave futebol',
                                      'tabela basquete'],
                      'nd_completa': '44905210',
                      'nome': 'APARELHOS E EQUIP. P/ ESPORTES E DIVERSOES',
                      'subitem': '10'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM APARELHOS ELETRODOMESTICOS E UTENSILIOS '
                                'PERMANENTES. GELADEIRAS, FOGOES, FORNOS MICRO-ONDAS, LIQUIDIFICADORES INDUSTRIAIS, '
                                'BEBEDOUROS E FREEZERS.',
                      'keywords': [   'eletrodomestico',
                                      'ar condicionado',
                                      'split',
                                      'geladeira',
                                      'refrigerador',
                                      'freezer',
                                      'fogao',
                                      'fogao industrial',
                                      'forno microondas',
                                      'microondas',
                                      'lavadora roupa',
                                      'maquina lavar',
                                      'secadora roupa',
                                      'aspirador po',
                                      'liquidificador industrial',
                                      'batedeira',
                                      'cafeteira eletrica',
                                      'ventilador',
                                      'ventilador parede',
                                      'ventilador teto',
                                      'circulador ar',
                                      'bebedouro',
                                      'purificador agua'],
                      'nd_completa': '44905212',
                      'nome': 'APARELHOS E UTENSILIOS DOMESTICOS',
                      'subitem': '12'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM ARMAMENTOS. ITENS E EXEMPLOS: ARMA, ARMAMENTO, '
                                'FUZIL, PISTOLA, REVOLVER, METRALHADORA.',
                      'keywords': ['arma', 'armamento', 'fuzil', 'pistola', 'revolver', 'metralhadora'],
                      'nd_completa': '44905214',
                      'nome': 'ARMAMENTOS',
                      'subitem': '14'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM COLECOES E MATERIAIS BIBLIOGRAFICOS. ITENS E '
                                'EXEMPLOS: LIVRO PERMANENTE, ENCICLOPEDIA, DICIONARIO BIBLIOTECA, COLECAO '
                                'BIBLIOGRAFICA.',
                      'keywords': [   'livro permanente',
                                      'enciclopedia',
                                      'dicionario biblioteca',
                                      'colecao bibliografica'],
                      'nd_completa': '44905218',
                      'nome': 'COLECOES E MATERIAIS BIBLIOGRAFICOS',
                      'subitem': '18'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EMBARCACOES. ITENS E EXEMPLOS: EMBARCACAO, BARCO, '
                                'LANCHA, BOTE, CANOA, MOTOR POPA.',
                      'keywords': ['embarcacao', 'barco', 'lancha', 'bote', 'canoa', 'motor popa'],
                      'nd_completa': '44905220',
                      'nome': 'EMBARCACOES',
                      'subitem': '20'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE MANOBRA E PATRULHAMENTO. ITENS E '
                                'EXEMPLOS: BARRACA CAMPANHA, CAMA CAMPANHA, FAROL BUSCA, SIRENE VIATURA.',
                      'keywords': ['barraca campanha', 'cama campanha', 'farol busca', 'sirene viatura'],
                      'nd_completa': '44905222',
                      'nome': 'EQUIPAMENTOS DE MANOBRA E PATRULHAMENTO',
                      'subitem': '22'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS PERMANENTES DE PROTECAO, SEGURANCA E '
                                'SOCORRO. EXTINTORES DE INCENDIO PERMANENTES, COLETES BALISTICOS, ESCADAS E SISTEMAS '
                                'DE ALARME.',
                      'keywords': [   'cofre',
                                      'cofre aco',
                                      'extintor permanente',
                                      'catraca',
                                      'camera seguranca',
                                      'cftv',
                                      'alarme seguranca',
                                      'sistema alarme',
                                      'cerca eletrica'],
                      'nd_completa': '44905224',
                      'nome': 'EQUIPAMENTO DE PROTECAO, SEGURANCA E SOCORRO',
                      'subitem': '24'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM INSTRUMENTOS MUSICAIS E ARTISTICOS. ITENS E '
                                'EXEMPLOS: INSTRUMENTO MUSICAL, VIOLAO, GUITARRA, TECLADO MUSICAL, SAXOFONE, TROMPETE, '
                                'BATERIA MUSICAL, CAIXA FANFARRA, CLARINETE.',
                      'keywords': [   'instrumento musical',
                                      'violao',
                                      'guitarra',
                                      'teclado musical',
                                      'saxofone',
                                      'trompete',
                                      'bateria musical',
                                      'caixa fanfarra',
                                      'clarinete'],
                      'nd_completa': '44905226',
                      'nome': 'INSTRUMENTOS MUSICAIS E ARTISTICOS',
                      'subitem': '26'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MAQUINAS E EQUIPAMENTOS DE NATUREZA INDUSTRIAL. '
                                'ITENS E EXEMPLOS: MAQUINA INDUSTRIAL, BETONEIRA, TORNO MECANICO, PRENSA INDUSTRIAL.',
                      'keywords': ['maquina industrial', 'betoneira', 'torno mecanico', 'prensa industrial'],
                      'nd_completa': '44905228',
                      'nome': 'MAQUINAS E EQUIPAMENTOS DE NATUREZA INDUSTRIAL',
                      'subitem': '28'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MAQUINAS E EQUIPAMENTOS ENERGETICOS. GRUPOS '
                                'GERADORES DE ENERGIA, TRANSFORMADORES ELETRICOS, PAINEIS SOLARES E NOBREAKS DE GRANDE '
                                'PORTE.',
                      'keywords': [   'gerador',
                                      'gerador energia',
                                      'gerador diesel',
                                      'nobreak',
                                      'no-break',
                                      'transformador',
                                      'estabilizador industrial'],
                      'nd_completa': '44905230',
                      'nome': 'MAQUINAS E EQUIPAMENTOS ENERGETICOS',
                      'subitem': '30'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MAQUINAS E EQUIPAMENTOS GRAFICOS. ITENS E EXEMPLOS: '
                                'GUILHOTINA PAPEL, PLASTIFICADORA, ENCADERNADORA, COPIADORA.',
                      'keywords': ['guilhotina papel', 'plastificadora', 'encadernadora', 'copiadora'],
                      'nd_completa': '44905232',
                      'nome': 'MAQUINAS E EQUIPAMENTOS GRAFICOS',
                      'subitem': '32'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE AUDIO, VIDEO E FOTO. CAMERAS '
                                'FOTOGRAFICAS, FILMADORAS, CAIXAS DE SOM ACUSTICAS, PROJETORES MULTIMIDIA E MESAS DE '
                                'SOM.',
                      'keywords': [   'camera',
                                      'camera digital',
                                      'camera fotografica',
                                      'filmadora',
                                      'projetor',
                                      'projetor multimidia',
                                      'datashow',
                                      'data show',
                                      'tela projecao',
                                      'caixa som',
                                      'caixa acustica',
                                      'amplificador som',
                                      'microfone sem fio',
                                      'televisor',
                                      'tv led',
                                      'smart tv',
                                      'mesa som'],
                      'nd_completa': '44905233',
                      'nome': 'EQUIPAMENTOS PARA AUDIO, VIDEO E FOTO',
                      'subitem': '33'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MAQUINAS E EQUIPAMENTOS DIVERSOS. COMPRESSORES DE '
                                'AR, LAVADORAS DE ALTA PRESSAO, BETONEIRAS E MOTORES ESTACIONARIOS.',
                      'keywords': [   'lavadora alta pressao',
                                      'vap',
                                      'furadeira bancada',
                                      'cortador grama',
                                      'aparador grama'],
                      'nd_completa': '44905234',
                      'nome': 'MAQUINAS, UTENSILIOS E EQUIPAMENTOS DIVERSOS',
                      'subitem': '34'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE PROCESSAMENTO DE DADOS. '
                                'COMPUTADORES DESKTOP, NOTEBOOKS, SERVIDORES, IMPRESSORAS A LASER, SCANNERS E '
                                'MONITORES.',
                      'keywords': ['material tic permanente', 'equipamento informatica'],
                      'nd_completa': '44905235',
                      'nome': 'MATERIAL DE TIC (PERMANENTE)',
                      'subitem': '35'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MAQUINAS, INSTALACOES E UTENS. DE ESCRITORIO. ITENS '
                                'E EXEMPLOS: RELOGIO PONTO, CALCULADORA MESA, ROTULADOR ELETRONICO, FRAGMENTADORA '
                                'PAPEL.',
                      'keywords': ['relogio ponto', 'calculadora mesa', 'rotulador eletronico', 'fragmentadora papel'],
                      'nd_completa': '44905236',
                      'nome': 'MAQUINAS, INSTALACOES E UTENS. DE ESCRITORIO',
                      'subitem': '36'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE TIC - ATIVOS DE REDE. ITENS E '
                                'EXEMPLOS: SWITCH, SWITCH REDE, ROTEADOR, FIREWALL, ACCESS POINT, RACK SERVIDOR.',
                      'keywords': ['switch', 'switch rede', 'roteador', 'firewall', 'access point', 'rack servidor'],
                      'nd_completa': '44905237',
                      'nome': 'EQUIPAMENTOS DE TIC - ATIVOS DE REDE',
                      'subitem': '37'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MAQ., FERRAMENTAS E UTENSILIOS DE OFICINA. ITENS E '
                                'EXEMPLOS: COMPRESSOR AR, COMPRESSOR, ESMERIL, MOTOESMERIL, MACACO JACARE, ELEVADOR '
                                'VEICULAR, FURADEIRA IMPACTO, LIXADEIRA ANGULAR, SERRA CIRCULAR, SERRA FITA, MAQUINA '
                                'SOLDA.',
                      'keywords': [   'compressor ar',
                                      'compressor',
                                      'esmeril',
                                      'motoesmeril',
                                      'macaco jacare',
                                      'elevador veicular',
                                      'furadeira impacto',
                                      'lixadeira angular',
                                      'serra circular',
                                      'serra fita',
                                      'maquina solda'],
                      'nd_completa': '44905238',
                      'nome': 'MAQ., FERRAMENTAS E UTENSILIOS DE OFICINA',
                      'subitem': '38'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIP. E UTENSILIOS HIDRAULICOS E ELETRICOS. ITENS '
                                'E EXEMPLOS: BOMBA DAGUA, MOTOBOMBA, BOMBA POCO, BOMBA SUBMERSA.',
                      'keywords': ['bomba dagua', 'motobomba', 'bomba poco', 'bomba submersa'],
                      'nd_completa': '44905239',
                      'nome': 'EQUIP. E UTENSILIOS HIDRAULICOS E ELETRICOS',
                      'subitem': '39'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MAQUINAS E EQUIPAMENTOS AGRIC. E RODOVIARIOS. ITENS '
                                'E EXEMPLOS: TRATOR, ROCADEIRA, ROCADEIRA GASOLINA, MOTOSSERRA, MOTO SERRA.',
                      'keywords': ['trator', 'rocadeira', 'rocadeira gasolina', 'motosserra', 'moto serra'],
                      'nd_completa': '44905240',
                      'nome': 'MAQUINAS E EQUIPAMENTOS AGRIC. E RODOVIARIOS',
                      'subitem': '40'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE TIC - COMPUTADORES, NOTEBOOKS, '
                                'TERMINAIS E ESTACOES DE TRABALHO.',
                      'keywords': ['computador', 'desktop', 'notebook', 'laptop', 'monitor', 'monitor led', 'tablet'],
                      'nd_completa': '44905241',
                      'nome': 'EQUIPAMENTOS DE TIC - COMPUTADORES',
                      'subitem': '41'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM MOBILIARIO EM GERAL. ARMARIOS DE ACO, MESAS DE '
                                'ESCRITORIO, CADEIRAS ERGONOMICAS, ESTANTES DE ACO, ARQUIVOS DESLIZANTES, BALCOES E '
                                'POLTRONAS.',
                      'keywords': [   'mobiliario',
                                      'movel',
                                      'moveis',
                                      'armario',
                                      'armario aco',
                                      'armario madeira',
                                      'arquivo aco',
                                      'cadeira',
                                      'cadeira giratoria',
                                      'cadeira fixa',
                                      'cadeira escritorio',
                                      'cadeira presidente',
                                      'cadeira diretor',
                                      'poltrona',
                                      'mesa',
                                      'mesa escritorio',
                                      'mesa reuniao',
                                      'mesa l',
                                      'mesa computador',
                                      'estante',
                                      'estante aco',
                                      'estante madeira',
                                      'gaveteiro',
                                      'gaveteiro volante',
                                      'sofa',
                                      'balcao',
                                      'banco',
                                      'banqueta',
                                      'beliche',
                                      'cama',
                                      'colchao',
                                      'escrivaninha',
                                      'roupeiro aco',
                                      'vestiario',
                                      'prateleira aco',
                                      'prancheta desenho',
                                      'mapoteca',
                                      'criado mudo'],
                      'nd_completa': '44905242',
                      'nome': 'MOBILIARIO EM GERAL',
                      'subitem': '42'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE TIC - SERVIDORES/STORAGE. ITENS E '
                                'EXEMPLOS: SERVIDOR, SERVIDOR REDE, STORAGE, NAS STORAGE.',
                      'keywords': ['servidor', 'servidor rede', 'storage', 'nas storage'],
                      'nd_completa': '44905243',
                      'nome': 'EQUIPAMENTOS DE TIC - SERVIDORES/STORAGE',
                      'subitem': '43'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE TIC - IMPRESSORAS. ITENS E '
                                'EXEMPLOS: IMPRESSORA, MULTIFUNCIONAL, IMPRESSORA LASER, IMPRESSORA TERMICA, SCANNER, '
                                'PLOTTER.',
                      'keywords': [   'impressora',
                                      'multifuncional',
                                      'impressora laser',
                                      'impressora termica',
                                      'scanner',
                                      'plotter'],
                      'nd_completa': '44905245',
                      'nome': 'EQUIPAMENTOS DE TIC - IMPRESSORAS',
                      'subitem': '45'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM EQUIPAMENTOS DE TIC - TELEFONIA. ITENS E EXEMPLOS: '
                                'APARELHO TELEFONICO, TELEFONE IP, TERMINAL TELEFONICO, VIDEOCONFERENCIA.',
                      'keywords': ['aparelho telefonico', 'telefone ip', 'terminal telefonico', 'videoconferencia'],
                      'nd_completa': '44905247',
                      'nome': 'EQUIPAMENTOS DE TIC - TELEFONIA',
                      'subitem': '47'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM VEICULOS DIVERSOS. AUTOMOVEIS, CAMINHOES, VIATURAS '
                                'OPERACIONAIS, MOTOCICLETAS, AMBULANCIAS E ONIBUS.',
                      'keywords': ['bicicleta', 'carrinho mao', 'empilhadeira', 'paleteira'],
                      'nd_completa': '44905248',
                      'nome': 'VEICULOS DIVERSOS',
                      'subitem': '48'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM PECAS E EQUIPAMENTOS NAO INCORPORAVEIS A IMOVEIS. '
                                'APARELHOS DE AR CONDICIONADO SPLIT, VENTILADORES DE TETO E CORTINAS DE AR.',
                      'keywords': ['persiana', 'cortina', 'tapete', 'toldos', 'biombo', 'divisoria removivel'],
                      'nd_completa': '44905251',
                      'nome': 'PECAS NAO INCORPORAVEIS A IMOVEIS',
                      'subitem': '51'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM VEICULOS DE TRACAO MECANICA. ITENS E EXEMPLOS: '
                                'VIATURA, AUTOMOVEL, CARRO, CAMINHAO, ONIBUS, MICROONIBUS, AMBULANCIA, CAMIONETE, VAN.',
                      'keywords': [   'viatura',
                                      'automovel',
                                      'carro',
                                      'caminhao',
                                      'onibus',
                                      'microonibus',
                                      'ambulancia',
                                      'camionete',
                                      'van'],
                      'nd_completa': '44905252',
                      'nome': 'VEICULOS DE TRACAO MECANICA',
                      'subitem': '52'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM AQUISICAO DE SOFTWARE PRONTO. ITENS E EXEMPLOS: '
                                'SOFTWARE, LICENCA SOFTWARE, LICENCA PERPETUA, SISTEMA OPERACIONAL.',
                      'keywords': ['software', 'licenca software', 'licenca perpetua', 'sistema operacional'],
                      'nd_completa': '44905255',
                      'nome': 'AQUISICAO DE SOFTWARE PRONTO',
                      'subitem': '55'},
                  {   'funcao': 'REGISTRA O VALOR DAS DESPESAS COM OUTROS EQUIPAMENTOS E MATERIAL PERMANENTE NAO '
                                'ESPECIFICADOS.',
                      'keywords': ['outro material permanente', 'equipamento permanente diverso'],
                      'nd_completa': '44905299',
                      'nome': 'OUTROS MATERIAIS PERMANENTES',
                      'subitem': '99'}]}

def identificar_grupo_nd(nd: str) -> str:
    """Identifica se a ND pertence ao grupo 339030, 449052 ou 339039."""
    if not nd:
        return "339030"
    nd_limpa = re.sub(r'\D', '', str(nd))
    for grupo in ["339030", "449052", "339039"]:
        if grupo in nd_limpa:
            return grupo
    if "30" in nd_limpa and ("3390" in nd_limpa or "9030" in nd_limpa):
        return "339030"
    if "52" in nd_limpa and ("4490" in nd_limpa or "9052" in nd_limpa):
        return "449052"
    if "39" in nd_limpa and ("3390" in nd_limpa or "9039" in nd_limpa):
        return "339039"
    return "339030"

def buscar_correspondencias_subitens(nd: str, descricao_item: str) -> List[Dict]:
    """
    Busca todas as correspondências de subitens para uma dada ND com base na FUNÇÃO oficial
    e no nome do subitem, extraindo os termos coincidentes.
    Retorna uma lista de dicionários ordenada por relevância (score decrescente).
    """
    if not descricao_item:
        return []

    grupo = identificar_grupo_nd(nd)
    if not grupo or grupo not in CATALOGO_SUBITENS:
        desc_norm = _normalizar_texto(descricao_item)
        if any(w in desc_norm for w in ["armario", "cadeira", "mesa", "computador", "notebook", "estante", "servidor"]):
            grupo = "449052"
        elif any(w in desc_norm for w in ["servico", "manutencao preventiva", "reparo em", "locacao"]):
            grupo = "339039"
        else:
            grupo = "339030"

    desc_norm = _normalizar_texto(descricao_item)
    palavras_desc = extrair_palavras_chave(descricao_item)
    if not palavras_desc:
        palavras_desc = [p for p in desc_norm.split() if len(p) >= 2]

    correspondencias = []

    for item in CATALOGO_SUBITENS[grupo]:
        funcao_norm = _normalizar_texto(item.get("funcao", ""))
        nome_norm = _normalizar_texto(item.get("nome", ""))
        keywords_norm = [_normalizar_texto(k) for k in item.get("keywords", [])]

        score = 0
        termos_coincidentes = []

        # 1. Match de frase inteira na FUNCAO ou NOME
        if len(desc_norm) > 4:
            if desc_norm in funcao_norm:
                score += 35
                termos_coincidentes.append(descricao_item[:35])
            elif desc_norm in nome_norm:
                score += 30
                termos_coincidentes.append(descricao_item[:30])

        # 2. Match de n-grams (pares de palavras consecutivas)
        tokens_desc = desc_norm.split()
        for i in range(len(tokens_desc) - 1):
            par = f"{tokens_desc[i]} {tokens_desc[i+1]}"
            if len(par) >= 6 and (tokens_desc[i] not in STOPWORDS_SUBITEM or tokens_desc[i+1] not in STOPWORDS_SUBITEM):
                if par in funcao_norm:
                    score += 18
                    if par not in termos_coincidentes:
                        termos_coincidentes.append(par)
                elif par in nome_norm:
                    score += 15
                    if par not in termos_coincidentes:
                        termos_coincidentes.append(par)

        # 3. Match de termos individuais na FUNÇÃO
        for p in palavras_desc:
            # Palavra inteira na FUNÇÃO
            if re.search(r'\b' + re.escape(p) + r'\b', funcao_norm):
                score += 8
                if p not in termos_coincidentes:
                    termos_coincidentes.append(p)
            elif p in funcao_norm:
                score += 4
                if p not in termos_coincidentes:
                    termos_coincidentes.append(p)

            # Palavra no NOME
            if re.search(r'\b' + re.escape(p) + r'\b', nome_norm):
                score += 7
                if p not in termos_coincidentes:
                    termos_coincidentes.append(p)

            # Palavra nas keywords
            for kw in keywords_norm:
                if p == kw or (len(p) >= 4 and p in kw):
                    score += 6
                    if p not in termos_coincidentes:
                        termos_coincidentes.append(p)
                    break

        if score >= 8:
            correspondencias.append({
                "subitem": item["subitem"],
                "nd_completa": item["nd_completa"],
                "nome": item["nome"],
                "funcao": item.get("funcao", ""),
                "score": score,
                "termos": termos_coincidentes
            })

    correspondencias.sort(key=lambda x: x["score"], reverse=True)
    # Se nenhuma atingiu 8 pontos mas houve match, pega a melhor correspondência
    if not correspondencias:
        for item in CATALOGO_SUBITENS[grupo]:
            # repete checagem mínima
            pass
    return correspondencias[:5]

_cache_classificacao_ia: Dict[str, Dict] = {}

def classificar_subitem_com_ia(nd: str, descricao_item: str) -> Optional[Dict]:
    """
    Utiliza IA (Gemini) para analisar a essência e finalidade do item e apontar
    com precisão o subitem correspondente da Natureza de Despesa (ND).
    Retorna dict com 'subitem', 'nome', 'justificativa' ou None.
    """
    if not descricao_item or not nd:
        return None
    
    chave_cache = f"{nd}_{descricao_item.strip().lower()}"
    if chave_cache in _cache_classificacao_ia:
        return _cache_classificacao_ia[chave_cache]
    
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        return None

    grupo = identificar_grupo_nd(nd)
    subitens_disponiveis = CATALOGO_SUBITENS.get(grupo, [])
    if not subitens_disponiveis:
        return None

    lista_subitens_txt = "\n".join([
        f"- {s['subitem']} ({s['nome']}): {s.get('funcao', '')[:140]}..."
        for s in subitens_disponiveis
    ])

    prompt = f"""Você é um auditor e especialista em Contabilidade Pública, SIAFI e Execução Orçamentária das Forças Armadas brasileiras.
Classifique com máxima exatidão o item abaixo no subitem mais apropriado da Natureza de Despesa {nd}.

Item: "{descricao_item}"

Subitens oficiais da ND {nd}:
{lista_subitens_txt}

Regras:
1. Avalie a finalidade e emprego real do material ou serviço (ex: vergalhão, ferro armado, cimento, areia e tijolo são materiais de construção civil e alvenaria para manutenção de bens imóveis, subitem 24 na ND 339030).
2. Selecione apenas 1 subitem da lista oficial.
3. Responda ESTRITAMENTE em formato JSON com:
{{
  "subitem": "código de 2 dígitos",
  "nome": "nome oficial do subitem",
  "justificativa": "explicação técnica sucinta (1 a 2 frases) justificando o enquadramento"
}}
"""

    models_to_try = ["gemini-3.8-flash", "gemini-3.6-flash"]
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "aistudio-build"
    }

    for model_name in models_to_try:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.1,
                    "maxOutputTokens": 400,
                    "responseMimeType": "application/json"
                }
            }
            resp = requests.post(url, json=payload, headers=headers, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                texto_resp = data.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                if texto_resp:
                    texto_limpo = re.sub(r'^```json\s*', '', texto_resp.strip())
                    texto_limpo = re.sub(r'\s*```$', '', texto_limpo.strip())
                    res_json = json.loads(texto_limpo)
                    
                    sub_cod = str(res_json.get("subitem", "")).strip().zfill(2)
                    cand_nome = obter_nome_subitem(nd, sub_cod)
                    resultado = {
                        "subitem": sub_cod,
                        "nome": cand_nome or res_json.get("nome", ""),
                        "justificativa": res_json.get("justificativa", ""),
                        "modelo": model_name
                    }
                    _cache_classificacao_ia[chave_cache] = resultado
                    return resultado
        except Exception:
            continue

    return None

def determinar_subitem(nd: str, descricao_item: str) -> str:
    """Retorna o código de 2 dígitos do subitem de maior pontuação ou vazio."""
    # Tenta usar cache de IA se disponível
    chave_cache = f"{nd}_{str(descricao_item).strip().lower()}"
    if chave_cache in _cache_classificacao_ia:
        return _cache_classificacao_ia[chave_cache]["subitem"]
    corrs = buscar_correspondencias_subitens(nd, descricao_item)
    if corrs:
        return corrs[0]["subitem"]
    return ""

def obter_nome_subitem(nd: str, subitem: str) -> str:
    """Retorna o nome por extenso do subitem."""
    if not subitem:
        return ""
    grupo = identificar_grupo_nd(nd)
    if grupo in CATALOGO_SUBITENS:
        sub_busca = str(subitem).strip().zfill(2)
        for cand in CATALOGO_SUBITENS[grupo]:
            if cand["subitem"] == sub_busca:
                return cand["nome"]
    return ""

def obter_funcao_subitem(nd: str, subitem: str) -> str:
    """Retorna a redação oficial da FUNÇÃO do subitem (SIAFI/MCASP)."""
    if not subitem:
        return ""
    grupo = identificar_grupo_nd(nd)
    if grupo in CATALOGO_SUBITENS:
        sub_busca = str(subitem).strip().zfill(2)
        for cand in CATALOGO_SUBITENS[grupo]:
            if cand["subitem"] == sub_busca:
                return cand.get("funcao", "")
    return ""

def listar_subitens_por_nd(nd: str) -> List[Dict]:
    """Retorna a lista completa de subitens de uma determinada ND."""
    grupo = identificar_grupo_nd(nd)
    return CATALOGO_SUBITENS.get(grupo, [])

def montar_opcoes_subitem(nd: str, descricao_item: str, subitem_atual: str = "", sugestao_ia: Optional[Dict] = None) -> Tuple[List[str], int, Dict[str, str]]:
    """
    Gera a lista completa de opções para o selectbox, colocando as correspondências
    encontradas na FUNÇÃO e pela IA no topo.
    Retorna: (opcoes, index_padrao, mapa_opcao_para_codigo)
    """
    correspondencias = buscar_correspondencias_subitens(nd, descricao_item)
    todos_subitens = listar_subitens_por_nd(nd)

    opcoes = []
    mapa_codigos = {}
    subitens_incluidos = set()

    # 0. Sugestão da IA (Gemini) se fornecida
    if sugestao_ia and sugestao_ia.get("subitem"):
        sub_ia = str(sugestao_ia["subitem"]).strip().zfill(2)
        nome_ia = sugestao_ia.get("nome") or obter_nome_subitem(nd, sub_ia)
        rotulo_ia = f"✨ {sub_ia} - {nome_ia} [Recomendação IA - Gemini]"
        opcoes.append(rotulo_ia)
        mapa_codigos[rotulo_ia] = sub_ia
        subitens_incluidos.add(sub_ia)

    # 1. Correspondências identificadas por palavras-chave na FUNÇÃO oficial
    for c in correspondencias:
        sub = c["subitem"]
        if sub in subitens_incluidos:
            continue
        nome = c["nome"]
        termos_str = ", ".join(c.get("termos", [])[:3])
        if termos_str:
            rotulo = f"🎯 {sub} - {nome} [Correspondência na Função: {termos_str}]"
        else:
            rotulo = f"🎯 {sub} - {nome}"
        opcoes.append(rotulo)
        mapa_codigos[rotulo] = sub
        subitens_incluidos.add(sub)

    # 2. Outros subitens da ND para seleção livre
    for s in todos_subitens:
        sub = s["subitem"]
        if sub not in subitens_incluidos:
            rotulo = f"📋 {sub} - {s['nome']}"
            opcoes.append(rotulo)
            mapa_codigos[rotulo] = sub
            subitens_incluidos.add(sub)

    # 3. Opção manual
    rotulo_manual = "✏️ Digitar outro código manualmente..."
    opcoes.append(rotulo_manual)
    mapa_codigos[rotulo_manual] = ""

    # Determina o índice padrão
    idx_selecionado = 0
    if subitem_atual:
        sub_alvo = str(subitem_atual).strip().zfill(2)
        for i, op in enumerate(opcoes):
            if mapa_codigos.get(op) == sub_alvo:
                idx_selecionado = i
                break
    elif sugestao_ia and sugestao_ia.get("subitem"):
        idx_selecionado = 0

    return opcoes, idx_selecionado, mapa_codigos

# =====================================================================


urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =====================================================================
# 1. CONFIGURAÇÃO DA PÁGINA & DESIGN SYSTEM
# =====================================================================
st.set_page_config(
    page_title="Sistema Integrado de Gestão Orçamentária & Pregões",
    page_icon="🇧🇷",
    layout="wide",
    initial_sidebar_state="expanded"
)

def injetar_estilos_customizados():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    /* =========================================================================
       TEMA DARK SLATE EXECUTIVO MILITAR (ALTA VISIBILIDADE E CONFORTO VISUAL)
       Compatibilidade total com Firefox, Chrome, Opera, Safari e Edge
       ========================================================================= */
    :root, html, body, .stApp {
        color-scheme: dark !important;
        background-color: #0f172a !important;
        color: #f8fafc !important;
        -webkit-font-smoothing: antialiased !important;
        -moz-osx-font-smoothing: grayscale !important;
        text-rendering: optimizeLegibility !important;
        --text-color: #f8fafc !important;
        --background-color: #0f172a !important;
        --secondary-background-color: #1e293b !important;
        --primary-color: #22c55e !important;
    }

    html, body, [class*="css"], .stMarkdown, p, h1, h2, h3, h4, h5, h6, input, select, textarea, button {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important;
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header[data-testid="stHeader"] {
        background: transparent !important;
    }

    /* Botão de abrir/fechar a barra lateral (Sidebar) */
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"],
    button[aria-label*="sidebar" i],
    button[data-testid="stSidebarCollapseButton"] {
        visibility: visible !important;
        display: inline-flex !important;
        opacity: 1 !important;
    }

    [data-testid="stSidebarCollapsedControl"] {
        background: #1e293b !important;
        border: 1px solid #334155 !important;
        border-radius: 8px !important;
        box-shadow: 0 2px 5px rgba(0,0,0,0.3) !important;
        padding: 4px !important;
        margin: 6px 0 0 10px !important;
    }
    [data-testid="stSidebarCollapsedControl"] svg {
        fill: #4ade80 !important;
    }
    
    .stApp {
        background-color: #0f172a !important;
    }

    .block-container {
        padding-top: 1.25rem !important;
        padding-bottom: 3rem !important;
        max-width: 96% !important;
    }

    /* Sidebar Dark */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0b1120 0%, #0f172a 100%) !important;
        border-right: 1px solid #1e293b !important;
        box-shadow: 4px 0 15px rgba(0, 0, 0, 0.4);
    }
    section[data-testid="stSidebar"] .block-container {
        padding-top: 1.5rem !important;
    }
    section[data-testid="stSidebar"] * {
        color: #e2e8f0;
    }

    /* Abas Dark Executivas */
    .stTabs [data-baseweb="tab-list"] {
        gap: 6px;
        background-color: #1e293b;
        padding: 6px;
        border-radius: 12px;
        border: 1px solid #334155;
        margin-bottom: 22px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 44px;
        padding: 0 18px;
        border-radius: 8px;
        font-weight: 600;
        font-size: 13.5px;
        color: #94a3b8 !important;
        -webkit-text-fill-color: #94a3b8 !important;
        -moz-text-fill-color: #94a3b8 !important;
        border: none !important;
        background-color: transparent;
        transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
        white-space: nowrap;
    }
    .stTabs [data-baseweb="tab"]:hover {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        background-color: #334155;
    }
    .stTabs [aria-selected="true"] {
        background-color: #0f172a !important;
        color: #4ade80 !important;
        -webkit-text-fill-color: #4ade80 !important;
        -moz-text-fill-color: #4ade80 !important;
        font-weight: 700 !important;
        box-shadow: 0 2px 6px -1px rgba(0, 0, 0, 0.4);
        border-bottom: 2.5px solid #22c55e !important;
    }

    /* Cartões de Métricas */
    div[data-testid="stMetric"] {
        background: #1e293b !important;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 18px 22px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
        transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        border-color: #475569;
        box-shadow: 0 8px 16px -2px rgba(0, 0, 0, 0.35);
    }
    div[data-testid="stMetricLabel"] {
        font-size: 11.5px !important;
        font-weight: 700 !important;
        color: #94a3b8 !important;
        -webkit-text-fill-color: #94a3b8 !important;
        -moz-text-fill-color: #94a3b8 !important;
        text-transform: uppercase !important;
        letter-spacing: 0.8px !important;
    }
    div[data-testid="stMetricValue"] {
        font-size: 26px !important;
        font-weight: 800 !important;
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        letter-spacing: -0.5px !important;
    }

    /* Botões Primários - Verde Exército Militar */
    .stButton button[kind="primary"], .stButton button[data-testid="baseButton-primary"] {
        background: linear-gradient(180deg, #15803d 0%, #166534 100%) !important;
        border: 1px solid #22c55e !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        -moz-text-fill-color: #ffffff !important;
        font-weight: 600 !important;
        border-radius: 8px !important;
        padding: 9px 20px !important;
        font-size: 14px !important;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.3) !important;
        transition: all 0.15s ease !important;
    }
    .stButton button[kind="primary"]:hover, .stButton button[data-testid="baseButton-primary"]:hover {
        background: linear-gradient(180deg, #16a34a 0%, #15803d 100%) !important;
        box-shadow: 0 4px 14px rgba(34, 197, 94, 0.35) !important;
        transform: translateY(-1px);
    }

    /* Botões Secundários */
    .stButton button[kind="secondary"], .stButton button[data-testid="baseButton-secondary"] {
        background-color: #1e293b !important;
        border: 1px solid #475569 !important;
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        font-weight: 600 !important;
        border-radius: 8px !important;
        padding: 9px 20px !important;
        font-size: 14px !important;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.2) !important;
        transition: all 0.15s ease !important;
    }
    .stButton button[kind="secondary"]:hover, .stButton button[data-testid="baseButton-secondary"]:hover {
        background-color: #334155 !important;
        border-color: #64748b !important;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        -moz-text-fill-color: #ffffff !important;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.3) !important;
    }

    /* Formulários e Containers */
    div[data-testid="stForm"] {
        background-color: #1e293b !important;
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 24px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
    }

    /* =========================================================================
       BLINDAGEM TOTAL DE ENTRADAS DE TEXTO (INPUTS, TEXTAREAS, SENHAS, SELECTS)
       Garante contraste impecável, fundo escuro harmonioso e digitação legível
       ========================================================================= */
    input,
    textarea,
    select,
    .stTextInput input,
    .stNumberInput input,
    .stDateInput input,
    .stTimeInput input,
    .stTextArea textarea,
    [data-baseweb="input"] input,
    [data-baseweb="base-input"] input,
    [data-baseweb="input"] textarea,
    [data-baseweb="base-input"] textarea,
    input[type="text"],
    input[type="password"],
    input[type="number"],
    input[type="search"],
    input[type="email"] {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        background-color: #0f172a !important;
        border-radius: 8px !important;
        border: 1px solid #475569 !important;
        font-size: 14px !important;
        font-weight: 500 !important;
        caret-color: #4ade80 !important;
        opacity: 1 !important;
    }

    /* Efeito de foco nítido ao digitar */
    input:focus,
    textarea:focus,
    select:focus,
    .stTextInput input:focus,
    .stNumberInput input:focus,
    .stTextArea textarea:focus,
    [data-baseweb="input"]:focus-within,
    [data-baseweb="base-input"]:focus-within {
        border-color: #22c55e !important;
        box-shadow: 0 0 0 3px rgba(34, 197, 94, 0.25) !important;
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        background-color: #0f172a !important;
    }

    /* Autofill compatível em Mozilla Firefox, Chrome, Opera, Safari */
    input:-webkit-autofill,
    input:-webkit-autofill:hover,
    input:-webkit-autofill:focus,
    input:-webkit-autofill:active {
        -webkit-box-shadow: 0 0 0 30px #0f172a inset !important;
        -webkit-text-fill-color: #f8fafc !important;
        caret-color: #4ade80 !important;
        transition: background-color 5000s ease-in-out 0s !important;
    }
    input:-moz-autofill,
    input:-moz-autofill:hover,
    input:-moz-autofill:focus {
        filter: none !important;
        background-color: #0f172a !important;
        color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
    }

    /* Placeholders visíveis e legíveis */
    ::placeholder,
    ::-webkit-input-placeholder,
    ::-moz-placeholder,
    :-moz-placeholder,
    :-ms-input-placeholder {
        color: #64748b !important;
        -webkit-text-fill-color: #64748b !important;
        -moz-text-fill-color: #64748b !important;
        opacity: 1 !important;
        font-weight: 400 !important;
    }

    /* Rótulos de campos (Labels) nítidos */
    label,
    [data-testid="stWidgetLabel"],
    [data-testid="stWidgetLabel"] label,
    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] span {
        color: #e2e8f0 !important;
        -webkit-text-fill-color: #e2e8f0 !important;
        -moz-text-fill-color: #e2e8f0 !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        opacity: 1 !important;
    }

    /* Menus suspensos (Selectbox / Multiselect) */
    .stSelectbox [data-baseweb="select"],
    .stMultiselect [data-baseweb="select"] {
        background-color: #0f172a !important;
        border-radius: 8px !important;
        border: 1px solid #475569 !important;
    }
    .stSelectbox [data-baseweb="select"] *,
    .stMultiselect [data-baseweb="select"] *,
    [data-baseweb="select"] span,
    [data-baseweb="select"] div {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        font-weight: 500 !important;
    }

    /* Lista suspensa de opções (Popover) */
    [data-baseweb="popover"],
    [data-baseweb="menu"],
    div[role="listbox"],
    ul[role="listbox"] {
        background-color: #1e293b !important;
        color: #f8fafc !important;
        border: 1px solid #475569 !important;
        border-radius: 8px !important;
        box-shadow: 0 8px 24px rgba(0,0,0,0.4) !important;
    }
    li[role="option"] {
        background-color: #1e293b !important;
        color: #f8fafc !important;
    }
    li[role="option"] span,
    li[role="option"] div,
    li[role="option"] * {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
    }
    li[role="option"]:hover,
    li[role="option"][aria-selected="true"] {
        background-color: #334155 !important;
        color: #4ade80 !important;
    }
    li[role="option"][aria-selected="true"] * {
        color: #4ade80 !important;
        -webkit-text-fill-color: #4ade80 !important;
        -moz-text-fill-color: #4ade80 !important;
        font-weight: 700 !important;
    }

    /* Tipografia geral, títulos, parágrafos e markdown legíveis */
    h1, h2, h3, h4, h5, h6,
    .stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4, .stMarkdown h5, .stMarkdown h6 {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
    }

    p, span, li,
    .stMarkdown p, .stMarkdown span, .stMarkdown li,
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] span,
    [data-testid="stMarkdownContainer"] li {
        color: #cbd5e1;
        opacity: 1 !important;
    }

    strong, b,
    .stMarkdown strong, .stMarkdown b,
    [data-testid="stMarkdownContainer"] strong,
    [data-testid="stMarkdownContainer"] b {
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        font-weight: 700 !important;
    }

    .stCaption, [data-testid="stCaptionContainer"], small {
        color: #94a3b8 !important;
        -webkit-text-fill-color: #94a3b8 !important;
        -moz-text-fill-color: #94a3b8 !important;
        opacity: 1 !important;
    }

    /* Radio buttons e Checkboxes */
    [data-testid="stRadio"] label,
    [data-testid="stCheckbox"] label,
    [data-testid="stRadio"] label span,
    [data-testid="stCheckbox"] label span {
        color: #e2e8f0 !important;
        -webkit-text-fill-color: #e2e8f0 !important;
        -moz-text-fill-color: #e2e8f0 !important;
        font-weight: 500 !important;
    }

    /* Expander estilizado Dark */
    div[data-testid="stExpander"] {
        background-color: #1e293b !important;
        border: 1px solid #334155 !important;
        border-radius: 10px;
        box-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
        overflow: hidden;
    }
    div[data-testid="stExpander"] summary,
    div[data-testid="stExpander"] summary span,
    div[data-testid="stExpander"] summary p {
        font-weight: 600 !important;
        color: #f8fafc !important;
        -webkit-text-fill-color: #f8fafc !important;
        -moz-text-fill-color: #f8fafc !important;
        font-size: 14.5px !important;
    }
    div[data-testid="stExpander"] summary svg {
        fill: #94a3b8 !important;
    }

    /* Alertas */
    div[data-testid="stAlert"] {
        border-radius: 10px !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
    }

    /* Tabelas e Dataframes */
    [data-testid="stDataFrame"], [data-testid="stDataEditor"], [data-testid="stTable"] {
        border: 1px solid #334155 !important;
        border-radius: 10px !important;
        background: #1e293b !important;
        color: #f8fafc !important;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2) !important;
    }
    [data-testid="stDataFrame"] canvas,
    [data-testid="stDataEditor"] canvas {
        color-scheme: dark !important;
    }
    table, th, td {
        color: #f8fafc !important;
    }
    hr {
        border-color: #334155 !important;
    }
    </style>
    """, unsafe_allow_html=True)

injetar_estilos_customizados()

# =====================================================================
# 2. CONSTANTES E CONEXÃO SUPABASE
# =====================================================================
DEFAULT_SUPABASE_URL = "https://oxneqoegehufjksvupji.supabase.co"
DEFAULT_SUPABASE_KEY = "sb_publishable_norqoENXSTwzga1rD-vU2A_NDIH7KeX"

def obter_credenciais_supabase() -> Tuple[str, str]:
    # 1. Variáveis de ambiente (Render, Docker, etc.)
    url = os.environ.get("SUPABASE_URL", "").strip()
    key = os.environ.get("SUPABASE_KEY", os.environ.get("SUPABASE_ANON_KEY", "")).strip()

    # 2. Secrets do Streamlit
    if not url or not key:
        try:
            if hasattr(st, "secrets"):
                if not url and "SUPABASE_URL" in st.secrets:
                    url = str(st.secrets["SUPABASE_URL"]).strip()
                if not key and "SUPABASE_KEY" in st.secrets:
                    key = str(st.secrets["SUPABASE_KEY"]).strip()
                if not key and "SUPABASE_ANON_KEY" in st.secrets:
                    key = str(st.secrets["SUPABASE_ANON_KEY"]).strip()
        except Exception:
            pass

    # 3. Session state (ajuste dinâmico na tela de login)
    if "custom_supabase_url" in st.session_state and st.session_state["custom_supabase_url"]:
        url = str(st.session_state["custom_supabase_url"]).strip()
    if "custom_supabase_key" in st.session_state and st.session_state["custom_supabase_key"]:
        key = str(st.session_state["custom_supabase_key"]).strip()

    # 4. Fallback padrão do projeto
    if not url:
        url = DEFAULT_SUPABASE_URL
    if not key:
        key = DEFAULT_SUPABASE_KEY

    return url, key

URL, KEY = obter_credenciais_supabase()

@st.cache_resource(show_spinner=False)
def inicializar_cliente_supabase(url_sb: str, key_sb: str) -> Optional[Client]:
    try:
        return create_client(url_sb, key_sb)
    except Exception:
        return None

supabase: Optional[Client] = inicializar_cliente_supabase(URL, KEY)

def testar_conexao_supabase(client_sb: Optional[Client]) -> Tuple[bool, str]:
    if client_sb is None:
        return False, "Cliente Supabase não pôde ser instanciado com as credenciais atuais."
    try:
        client_sb.table("usuarios").select("id").limit(1).execute()
        return True, "Conexão com o banco de dados Supabase ativa e respondendo perfeitamente."
    except Exception as e:
        msg = str(e)
        if "Name or service not known" in msg or "ConnectError" in msg or "gaierror" in msg:
            return False, f"Servidor não encontrado no DNS ({msg}). O projeto pode estar pausado por inatividade no painel do Supabase."
        return False, msg

def formatar_erro_supabase(e: Exception, contexto: str = "operação") -> str:
    msg = str(e)
    if "Name or service not known" in msg or "ConnectError" in msg or "gaierror" in msg:
        return (
            f"🚨 **Falha de Conexão com o Supabase:** O servidor do banco de dados (`{URL}`) não pôde ser localizado (DNS / Name or service not known).\n\n"
            "**Causa provável:** O projeto no Supabase foi **pausado por inatividade** (comum no plano gratuito após 7 dias sem uso).\n\n"
            "👉 **Como resolver agora:**\n"
            "1. Acesse o painel do [Supabase Dashboard](https://supabase.com/dashboard)\n"
            "2. Localize seu projeto e clique no botão **'Restore Project'** (Restaurar Projeto)\n"
            "3. Aguarde 1 a 2 minutos para que o DNS e os serviços voltem a responder\n"
            "4. Recarregue esta página e faça o login normalmente.\n\n"
            "*Se você criou um novo projeto com outra URL e Chave, você pode informá-las no painel 'Configurações de Conexão' abaixo ou nas variáveis `SUPABASE_URL` e `SUPABASE_KEY` do Render.*"
        )
    return f"Erro ao realizar {contexto}: {msg}"

# Rotina de Keep-Alive em segundo plano (evita inatividade de 7 dias do Supabase)
import threading

def _iniciar_keep_alive_background():
    def _loop():
        while True:
            try:
                time.sleep(43200) # Ping a cada 12 horas
                url_k, key_k = obter_credenciais_supabase()
                sb_k = inicializar_cliente_supabase(url_k, key_k)
                if sb_k:
                    sb_k.table("usuarios").select("id").limit(1).execute()
            except Exception:
                pass

    if not getattr(st, "_keep_alive_thread_ativa", False):
        st._keep_alive_thread_ativa = True
        th = threading.Thread(target=_loop, daemon=True)
        th.start()

_iniciar_keep_alive_background()

SIASG_BASE = "https://www2.comprasnet.gov.br/siasgnet-atasrp/public"
URL_PESQUISA_SIASG = f"{SIASG_BASE}/pesquisarLicitacaoSRP.do"
URL_ITENS_SIASG = f"{SIASG_BASE}/pesquisarItemSRP.do"
URL_VISUALIZAR_ITEM_SIASG = f"{SIASG_BASE}/visualizarItemSRP.do"

BASE_COMPRAS_API = "https://dadosabertos.compras.gov.br"
URL_ARP_CONSULTA = f"{BASE_COMPRAS_API}/modulo-arp/1_consultarARP"
URL_ARP_ITENS = f"{BASE_COMPRAS_API}/modulo-arp/2_consultarARPItem"
URL_ARP_ITENS_ID = f"{BASE_COMPRAS_API}/modulo-arp/2.1_consultarARPItem_Id"
URL_ARP_UNIDADES_ITEM = f"{BASE_COMPRAS_API}/modulo-arp/3_consultarUnidadesItem"
URL_ARP_EMPENHOS_SALDO = f"{BASE_COMPRAS_API}/modulo-arp/4_consultarEmpenhosSaldoItem"
URL_ARP_ADESOES_ITEM = f"{BASE_COMPRAS_API}/modulo-arp/5_consultarAdesoesItem"

HEADERS_API = {
    "accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
HEADERS_HTTP = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# =====================================================================
# 3. FUNÇÕES UTILITÁRIAS DO SISTEMA
# =====================================================================
def hash_senha(senha: str) -> str:
    """Gera hash criptográfico SHA-256 para senhas."""
    if not senha:
        return ""
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()

def checar_senha(senha_digitada: str, senha_db: str) -> bool:
    """Valida senha suportando hash seguro SHA-256 e texto simples antigo."""
    if not senha_db:
        return False
    if senha_db == senha_digitada:
        return True
    return senha_db == hash_senha(senha_digitada)

def formatar_cnpj(cnpj_raw: str) -> str:
    """Padroniza CNPJ no formato 00.000.000/0000-00."""
    if not cnpj_raw:
        return "NÃO INFORMADO"
    apenas_numeros = re.sub(r"\D", "", str(cnpj_raw))
    if len(apenas_numeros) == 14:
        return f"{apenas_numeros[:2]}.{apenas_numeros[2:5]}.{apenas_numeros[5:8]}/{apenas_numeros[8:12]}-{apenas_numeros[12:]}"
    return cnpj_raw.strip().upper()

def extrair_ano(nc_nome: str) -> str:
    """Extrai os 4 dígitos iniciais se forem ano, senão agrupa como 'Sem Ano' para segurança de abas Excel."""
    if len(nc_nome) >= 4 and nc_nome[:4].isdigit():
        return nc_nome[:4]
    return "Sem Ano"

def _agora_brasilia() -> datetime.datetime:
    """Retorna data/hora atual no fuso horário oficial de Brasília (UTC-3)."""
    tz_br = datetime.timezone(datetime.timedelta(hours=-3))
    return datetime.datetime.now(tz_br)

def _ano_calendario_atual() -> str:
    """Retorna o ano calendário corrente em Brasília (ex.: '2026', e automaticamente '2027' na virada do ano)."""
    return str(_agora_brasilia().year)

def limpar_nome_aba(nome: str) -> str:
    """Remove caracteres proibidos pelo Excel em títulos de abas e limita a 30 caracteres."""
    if not nome:
        return "Resumo"
    nome_limpo = re.sub(r"[\/\\:\?\*\[\]]", "-", str(nome)).strip()
    return nome_limpo[:30]

def converter_para_float(val_str: str) -> float:
    """Converte valores em formatos numéricos variados para float com segurança."""
    if not val_str:
        return 0.0
    s = str(val_str).strip()
    s = re.sub(r"[^\d,\.]", "", s)
    if not s:
        return 0.0
    if "," in s and "." in s:
        if s.find(".") < s.find(","):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0

def limpar_descricao_ata(texto: str) -> str:
    """Extrai estritamente a especificação do material, removendo metadados de tabelas e cabeçalhos."""
    if not texto:
        return ""
    
    t = texto.replace("\xa0", " ").strip()
    
    # 1. Divisores de campos do Comprasnet e Contratos.gov.br
    divisores = [
        r"código do item", r"codigo do item",
        r"tipo do item", r"tipo de item",
        r"unidade de fornecimento", r"unidade de medida", r"unidade de compra",
        r"critério de julgamento", r"criterio de julgamento",
        r"critério de valor", r"criterio de valor",
        r"situação", r"situacao",
        r"vigência inicial", r"vigencia inicial",
        r"vigência final", r"vigencia final",
        r"quantidade solicitada", r"quantidade homologada", r"quantidade registrada",
        r"quantidade total", r"quantidade máxima", r"quantidade",
        r"valor estimado", r"valor homologado", r"valor unitário", r"valor unitario",
        r"valor total", r"saldo para empenho", r"saldo a empenhar", r"saldo empenho",
        r"classificação cnpj", r"classificação", r"classificacao",
        r"cnpj", r"fornecedor", r"razão social", r"razao social",
        r"marca/fabricante", r"marca", r"fabricante", r"modelo", r"versão", r"versao",
        r"tratamento diferenciado", r"aplicabilidade margem", r"decreto 7174",
        r"subcontratação", r"subcontratacao",
        r"informações complementares", r"informacoes complementares",
        r"item do tr", r"item da compra", r"item do pregão",
        r"item\s*:\s*\d+", r"grupo\s*:\s*\d+",
        r"benefício", r"beneficio", r"local de entrega", r"prazo de entrega"
    ]
    
    # Corta antes do primeiro divisor de sistema encontrado
    padrao_regex = r"(?:\b(?:" + "|".join(divisores) + r")\s*[:\-])"
    partes = re.split(padrao_regex, t, flags=re.IGNORECASE)
    if partes:
        t = partes[0].strip()

    # 2. Remove prefixos de cabeçalho de descrição
    t = re.sub(r"^(?:especificação|especificacao|descrição detalhada|descrição do item|descrição|descricao|especificação técnica|objeto)\s*[:\-]\s*", "", t, flags=re.IGNORECASE).strip()
    
    # 3. Remove código CATMAT inicial do SIASG (ex: '603635 - Caixa' -> 'Caixa')
    t = re.sub(r"^\d{4,8}\s*[-–]\s*", "", t).strip()

    # 4. Remove numeração de item inicial (ex: 'Item 1 - ' ou '1 - ')
    t = re.sub(r"^(?:item\s*)?\d{1,4}\s*[-–:]\s*", "", t, flags=re.IGNORECASE).strip()

    # 5. Remove pontuações estranhas residuais e normaliza espaços
    t = re.sub(r"\s+", " ", t).strip(" ,;:-")
    return t

def limpar_nome_fornecedor(texto: str, cnpj: str = "") -> str:
    """Extrai estritamente a Razão Social limpa da empresa, eliminando cabeçalhos de tabela colados, CNPJ e valores."""
    if not texto:
        return ""
    t = texto.replace("\xa0", " ").strip()

    # Se o CNPJ estiver no texto, pega o que vem após ele (onde geralmente fica a Razão Social)
    if cnpj and cnpj in t:
        partes = t.split(cnpj)
        if len(partes) > 1 and len(partes[1].strip()) >= 3:
            t = partes[1].strip()
        else:
            t = partes[0].strip()

    # Remove qualquer CNPJ residual do texto
    t = re.sub(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", " ", t)

    # Remove termos de cabeçalho colados de tabelas do Contratos.gov.br
    cabecalhos_lixo = [
        r"classificação", r"classificacao", r"cnpj", r"fornecedor",
        r"razão social", r"razao social", r"quantidade total", r"quantidade homologada",
        r"quantidade registrada", r"quantidade", r"valor unitário", r"valor unitario",
        r"vlr\. unitário", r"vlr unitário", r"vlr", r"total", r"item", r"marca", r"modelo"
    ]
    padrao_cab = r"\b(?:" + "|".join(cabecalhos_lixo) + r")\b"
    t = re.sub(padrao_cab, " ", t, flags=re.IGNORECASE)

    # Remove sequenciais de classificação no início (ex: '001', '01', '1 -')
    t = re.sub(r"^\s*\d{1,4}\s*[-–]?\s*", "", t)

    # Corta assim que encontra o início de valores/quantidades (ex: '50,0000', 'R$ 157,00')
    t = re.split(r"(?:\d+[\.,]\d+|R\$|\b\d+\s*$)", t)[0].strip()

    # Limpa pontuações nas extremidades e normaliza espaços
    t = re.sub(r"^[\s\-_:.]+|[\s\-_:.]+$", "", t).strip()
    t = re.sub(r"\s+", " ", t).strip()

    # Se o nome ficou vazio ou apenas com números/pontos e temos o CNPJ, consulta a Razão Social oficial
    if (not t or len(re.findall(r"[A-Za-zÀ-ÿ]{3,}", t)) == 0) and cnpj:
        nome_oficial = consultar_razao_social_cnpj(cnpj)
        if nome_oficial:
            return nome_oficial

    return t

@st.cache_data(ttl=86400)
def consultar_razao_social_cnpj(cnpj: str) -> str:
    """Consulta a Razão Social oficial da empresa pelo CNPJ via APIs governamentais abertas com cache de 24h."""
    if not cnpj:
        return ""
    clean = "".join(filter(str.isdigit, str(cnpj)))
    if len(clean) != 14:
        return ""

    # 1. BrasilAPI (aberta, ultrarrápida, sem rate limit restritivo)
    try:
        url = f"https://brasilapi.com.br/api/cnpj/v1/{clean}"
        r = requests.get(url, timeout=3, headers={'User-Agent': 'Mozilla/5.0'})
        if r.ok:
            data = r.json()
            nome = data.get("razao_social") or data.get("nome") or ""
            if nome:
                return nome.strip().upper()
    except Exception:
        pass

    # 2. Minha Receita (fallback rápido)
    try:
        url = f"https://minhareceita.org/{clean}"
        r = requests.get(url, timeout=3, headers={'User-Agent': 'Mozilla/5.0'})
        if r.ok:
            data = r.json()
            nome = data.get("razao_social") or data.get("nome") or ""
            if nome:
                return nome.strip().upper()
    except Exception:
        pass

    # 3. ReceitaWS (fallback de segurança)
    try:
        url = f"https://receitaws.com.br/v1/cnpj/{clean}"
        r = requests.get(url, timeout=3, headers={'User-Agent': 'Mozilla/5.0'})
        if r.ok:
            data = r.json()
            nome = data.get("nome") or data.get("razao_social") or ""
            if nome:
                return nome.strip().upper()
    except Exception:
        pass

    return ""

# =====================================================================
# 4. MÓDULO DE INTEGRAÇÃO API DADOS ABERTOS COMPRAS.GOV.BR (MÓDULO 08 - ARP)
# =====================================================================
import threading as _threading_arp
_arp_thread_local = _threading_arp.local()
_arp_rl_lock = _threading_arp.Lock()
_arp_cooldown_until = 0.0

def _aguardar_cooldown_arp() -> None:
    with _arp_rl_lock:
        alvo = _arp_cooldown_until
    agora = time.monotonic()
    if alvo > agora:
        time.sleep(min(alvo - agora, 8.5))

def _registrar_cooldown_arp(segundos: float) -> float:
    esp = max(2.0, min(float(segundos), 9.0))
    novo_alvo = time.monotonic() + esp
    with _arp_rl_lock:
        global _arp_cooldown_until
        if novo_alvo > _arp_cooldown_until:
            _arp_cooldown_until = novo_alvo
    return esp

def _criar_sessao_http() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=2,
        connect=2,
        read=0,
        status=1,
        backoff_factor=0.5,
        respect_retry_after_header=True,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS", "POST"]
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=16, pool_maxsize=16)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session

@st.cache_resource
def get_http_session() -> requests.Session:
    return _criar_sessao_http()

def _get_thread_session() -> requests.Session:
    sess = getattr(_arp_thread_local, "session", None)
    if sess is None:
        sess = _criar_sessao_http()
        _arp_thread_local.session = sess
    return sess

def _tem_contexto_streamlit() -> bool:
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        return get_script_run_ctx() is not None
    except Exception:
        return False

def _fmt_qtd_api(val) -> str:
    try:
        f = float(val)
    except Exception:
        return "0"
    if f <= 0:
        return "0"
    if f == int(f):
        return str(int(f))
    return f"{f:.4f}".rstrip("0").rstrip(".") or "0"

def _norm_item_num(val) -> str:
    s = str(val or "").strip()
    if not s:
        return ""
    if s.isdigit():
        return str(int(s))
    return s

def _extrair_vigencia_iso(val: str) -> str:
    s = str(val or "").strip()
    return s[:10] if len(s) >= 10 else ""

def _arp_get_paginado(
    session: requests.Session,
    url: str,
    base_params: Dict,
    timeout: int = 14
) -> Tuple[List[Dict], Optional[str]]:
    """Executa GET paginado na API Dados Abertos Compras.gov.br com controle de 429, ReadTimeout e paginasRestantes."""
    todos: List[Dict] = []
    pagina = 1
    while pagina <= 50:
        params = dict(base_params)
        params["pagina"] = pagina
        params["tamanhoPagina"] = int(params.get("tamanhoPagina") or 500)

        data = None
        encerrou_pagina = False
        ultimo_erro: Optional[str] = None

        for tentativa in range(1, 4):
            _aguardar_cooldown_arp()
            try:
                res = session.get(url, params=params, headers=HEADERS_API, timeout=(6, timeout))
                if res.status_code == 429:
                    ra_raw = str(res.headers.get("Retry-After") or "").strip()
                    try:
                        ra_val = float(ra_raw) if ra_raw else (2.5 * tentativa)
                    except Exception:
                        ra_val = 2.5 * tentativa
                    esp = _registrar_cooldown_arp(ra_val)
                    ultimo_erro = f"HTTP 429 (Limite de requisições da API Compras.gov.br; aguarde {esp:.0f}s)"
                    if tentativa < 3:
                        time.sleep(esp)
                        continue
                    return todos, ultimo_erro

                if res.status_code == 204 or not res.text or not res.text.strip():
                    encerrou_pagina = True
                    ultimo_erro = None
                    break

                if res.status_code in (500, 502, 503, 504) and tentativa < 2:
                    ultimo_erro = f"HTTP {res.status_code}"
                    time.sleep(1.0)
                    continue

                if not res.ok:
                    msg_err = f"HTTP {res.status_code}"
                    try:
                        err_json = res.json()
                        if isinstance(err_json, dict):
                            msg_err = err_json.get("message") or err_json.get("mensagem") or err_json.get("error") or msg_err
                    except Exception:
                        pass
                    return todos, msg_err

                data = res.json()
                ultimo_erro = None
                break
            except requests.exceptions.Timeout:
                ultimo_erro = f"Tempo limite excedido (timeout={timeout}s) ao consultar a API do Compras.gov.br."
                if tentativa < 2:
                    time.sleep(0.8)
                    continue
                return todos, ultimo_erro
            except Exception as e:
                ultimo_erro = str(e)
                if tentativa < 2 and ("timed out" in ultimo_erro.lower() or "connection" in ultimo_erro.lower()):
                    time.sleep(0.8)
                    continue
                return todos, ultimo_erro

        if encerrou_pagina:
            break
        if ultimo_erro:
            return todos, ultimo_erro
        if not isinstance(data, dict):
            break

        resultado = data.get("resultado") or []
        if isinstance(resultado, list) and resultado:
            todos.extend(resultado)

        try:
            paginas_restantes = int(data.get("paginasRestantes") or 0)
        except Exception:
            paginas_restantes = 0

        if paginas_restantes <= 0 or not resultado:
            break
        pagina += 1

    return todos, None

def extrair_pregoes_por_ano(session: requests.Session, uasg: str, ano: str) -> List[Dict]:
    """Passo 1: Lista Atas/Pregões da UASG no ano via GET /modulo-arp/1_consultarARP."""
    uasg_clean = re.sub(r"\D", "", str(uasg or "").strip()) or str(uasg or "").strip()
    ano_clean = str(ano).strip()

    params = {
        "codigoUnidadeGerenciadora": uasg_clean,
        "dataVigenciaInicialMin": f"{ano_clean}-01-01",
        "dataVigenciaInicialMax": f"{ano_clean}-12-31",
        "tamanhoPagina": 500,
    }
    registros, erro = _arp_get_paginado(session, URL_ARP_CONSULTA, params, timeout=18)
    if erro and not registros:
        raise RuntimeError(erro)

    agrupados: Dict[Tuple[str, str, str], Dict] = {}
    for reg in registros:
        if reg.get("ataExcluido") is True:
            continue

        uasg_row = str(reg.get("codigoUnidadeGerenciadora") or uasg_clean).strip()
        num_compra = str(reg.get("numeroCompra") or "").strip()
        ano_compra = str(reg.get("anoCompra") or ano_clean).strip()
        if not num_compra:
            continue

        modalidade = str(reg.get("nomeModalidadeCompra") or "Pregão").strip()
        cod_mod_raw = str(reg.get("codigoModalidadeCompra") or "5").strip()
        cod_mod_siasg = str(int(cod_mod_raw)) if cod_mod_raw.isdigit() else "5"
        num_licitacao = f"{num_compra}/{ano_compra}" if ano_compra else num_compra
        num_ata = str(reg.get("numeroAtaRegistroPreco") or "").strip()
        objeto = str(reg.get("objeto") or "").strip()
        link_ata = str(reg.get("linkAtaPNCP") or "").strip()
        link_compra = str(reg.get("linkCompraPNCP") or "").strip()
        pncp_ata_id = str(reg.get("numeroControlePncpAta") or "").strip()
        id_compra = str(reg.get("idCompra") or "").strip()
        vig_ini = _extrair_vigencia_iso(reg.get("dataVigenciaInicial") or "")
        vig_fim = _extrair_vigencia_iso(reg.get("dataVigenciaFinal") or "")

        chave = (uasg_row, num_compra, ano_compra)
        if chave not in agrupados:
            agrupados[chave] = {
                "UASG": uasg_row,
                "Modalidade": modalidade,
                "Modalidade Código": cod_mod_siasg,
                "Nº da Licitação": num_licitacao,
                "Ano": ano_compra,
                "Objeto": objeto,
                "Nº Compra": num_compra,
                "Ano Compra": ano_compra,
                "Código Licitação": id_compra,
                "Link Contratos": link_compra or link_ata,
                "Atas List": [],
                "Atas": "",
                "Ata Links Map": {},
                "Ata Pncp Map": {},
                "Vigencia Min": vig_ini or f"{ano_clean}-01-01",
                "Vigencia Max": vig_ini or f"{ano_clean}-12-31",
                "Vigência Inicial": vig_ini,
                "Vigência Final": vig_fim,
            }

        entry = agrupados[chave]
        if num_ata and num_ata not in entry["Atas List"]:
            entry["Atas List"].append(num_ata)
        if num_ata and link_ata:
            entry["Ata Links Map"][num_ata] = link_ata
        if num_ata and pncp_ata_id:
            entry["Ata Pncp Map"][num_ata] = pncp_ata_id
        if not entry["Link Contratos"] and (link_compra or link_ata):
            entry["Link Contratos"] = link_compra or link_ata
        if not entry["Objeto"] and objeto:
            entry["Objeto"] = objeto
        if vig_ini:
            if not entry["Vigência Inicial"] or vig_ini < entry["Vigência Inicial"]:
                entry["Vigência Inicial"] = vig_ini
            if vig_ini < entry["Vigencia Min"]:
                entry["Vigencia Min"] = vig_ini
            if vig_ini > entry["Vigencia Max"]:
                entry["Vigencia Max"] = vig_ini
        if vig_fim:
            if not entry["Vigência Final"] or vig_fim > entry["Vigência Final"]:
                entry["Vigência Final"] = vig_fim

    dados = []
    for entry in agrupados.values():
        entry["Atas List"] = sorted(entry["Atas List"])
        entry["Atas"] = ", ".join(entry["Atas List"])
        dados.append(entry)

    return dados

def _extrair_pregoes_siasgnet_por_ano(uasg: str, ano: str) -> List[Dict]:
    """Lista 100% dos Pregões/Concorrências SRP da UASG no ano diretamente do SIASGnet (mesmo sem Ata sincronizada na API)."""
    from bs4 import BeautifulSoup
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    uasg_clean = re.sub(r"\D", "", str(uasg or "").strip()) or str(uasg or "").strip()
    ano_clean = str(ano).strip()
    sess = _criar_sessao_http()
    dados_map: Dict[Tuple[str, str], Dict] = {}

    def _parse_pagina_lic(html: str) -> None:
        sp = BeautifulSoup(html, "html.parser")
        tbl = sp.find("table", id="licitacao") or next(
            (t for t in sp.find_all("table") if "UASG" in t.get_text() and "Licita" in t.get_text()),
            None
        )
        if not tbl:
            return
        for tr in tbl.find_all("tr")[1:]:
            tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(tds) < 4:
                continue
            uasg_row = re.sub(r"\D", "", tds[0]) or uasg_clean
            mod_nome = tds[1] or "Pregão Eletrônico"
            num_lic = tds[2].strip()
            objeto = tds[3].strip()
            if not num_lic:
                continue

            cod_mod_siasg = "3" if "concorr" in mod_nome.lower() else "5"
            num_compra = num_lic.split("/")[0].strip()
            ano_compra = num_lic.split("/")[1].strip() if "/" in num_lic else ano_clean
            cod_lic_srp = ""

            a_tag = tr.find("a")
            if a_tag and a_tag.get("href"):
                m_sel = re.search(
                    r"selecionarLicitacao\(\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*'([^']*)'\s*,\s*(\d+)",
                    a_tag["href"],
                    re.S
                )
                if m_sel:
                    uasg_row = m_sel.group(1).strip() or uasg_row
                    cod_mod_siasg = m_sel.group(2).strip() or cod_mod_siasg
                    num_compra = m_sel.group(3).strip() or num_compra
                    ano_compra = m_sel.group(4).strip() or ano_compra
                    cod_lic_srp = m_sel.group(5).strip()
                    num_lic = f"{num_compra}/{ano_compra}" if ano_compra else num_compra

            chave = (uasg_row, num_lic)
            if chave not in dados_map:
                dados_map[chave] = {
                    "UASG": uasg_row,
                    "Modalidade": mod_nome,
                    "Modalidade Código": cod_mod_siasg,
                    "Nº da Licitação": num_lic,
                    "Ano": ano_compra,
                    "Objeto": objeto,
                    "Nº Compra": num_compra,
                    "Ano Compra": ano_compra,
                    "Código Licitação": cod_lic_srp,
                    "Link Contratos": "",
                    "Atas List": [],
                    "Atas": "",
                    "Ata Links Map": {},
                    "Ata Pncp Map": {},
                    "Vigencia Min": f"{ano_compra}-01-01",
                    "Vigencia Max": f"{max(int(ano_compra) + 1, datetime.datetime.now().year)}-12-31" if ano_compra.isdigit() else f"{datetime.datetime.now().year}-12-31",
                    "Vigência Inicial": "",
                    "Vigência Final": "",
                }

    try:
        sess.get(f"{URL_PESQUISA_SIASG}?method=iniciar", headers=HEADERS_HTTP, verify=False, timeout=15)
        r_p1 = sess.post(
            f"{URL_PESQUISA_SIASG}?method=pesquisar",
            data=[
                ("parametro.uasg.numeroUasg", uasg_clean),
                ("parametro.anoLicitacao", ano_clean),
                ("parametro.codigosModalidadeCompra", "3"),
                ("parametro.codigosModalidadeCompra", "5"),
                ("parametro.consideraApenasAtasVigentes", "false"),
            ],
            headers=HEADERS_HTTP,
            verify=False,
            timeout=15,
        )
        if not r_p1.ok:
            return []
        _parse_pagina_lic(r_p1.text)

        p_nums = sorted({int(p) for p in re.findall(r"numeroPagina=(\d+)", r_p1.text) if int(p) > 1})
        for pn in p_nums:
            url_pg = (
                f"{URL_PESQUISA_SIASG}?parametro.codigosModalidadeCompra=3"
                f"&parametro.codigosModalidadeCompra=5"
                f"&parametro.consideraApenasAtasVigentes=false"
                f"&numeroPagina={pn}"
                f"&parametro.uasg.numeroUasg={uasg_clean}"
                f"&method=pesquisar"
                f"&parametro.anoLicitacao={ano_clean}"
            )
            rp = sess.get(url_pg, headers=HEADERS_HTTP, verify=False, timeout=15)
            if rp.ok:
                _parse_pagina_lic(rp.text)
    except Exception:
        return []

    return list(dados_map.values())

def extrair_pregoes_siasg(uasg: str, anos: List[str]) -> Tuple[pd.DataFrame, Optional[str]]:
    """Consulta Pregões/ARPs da UASG combinando SIASGnet (lista completa) + API Dados Abertos Compras.gov.br (Atas/PNCP/Vigências)."""
    todos_por_chave: Dict[Tuple[str, str], Dict] = {}
    erros: List[str] = []

    anos_validos = [str(a).strip() for a in (anos or []) if str(a).strip()]
    if not anos_validos:
        return pd.DataFrame(), None

    def _mesclar_linha(row: Dict) -> None:
        chave = (row["UASG"], row["Nº da Licitação"])
        if chave not in todos_por_chave:
            todos_por_chave[chave] = row
            return
        atual = todos_por_chave[chave]
        for ata in row.get("Atas List", []):
            if ata not in atual["Atas List"]:
                atual["Atas List"].append(ata)
        atual["Atas List"] = sorted(atual["Atas List"])
        atual["Atas"] = ", ".join(atual["Atas List"])
        atual["Ata Links Map"].update(row.get("Ata Links Map", {}))
        atual.setdefault("Ata Pncp Map", {}).update(row.get("Ata Pncp Map", {}))
        if row.get("Vigência Inicial"):
            if not atual.get("Vigência Inicial") or row["Vigência Inicial"] < atual["Vigência Inicial"]:
                atual["Vigência Inicial"] = row["Vigência Inicial"]
            if not atual.get("Vigencia Min") or row["Vigencia Min"] < atual["Vigencia Min"]:
                atual["Vigencia Min"] = row.get("Vigencia Min") or row["Vigência Inicial"]
        if row.get("Vigência Final"):
            if not atual.get("Vigência Final") or row["Vigência Final"] > atual["Vigência Final"]:
                atual["Vigência Final"] = row["Vigência Final"]
            if not atual.get("Vigencia Max") or row["Vigencia Max"] > atual["Vigencia Max"]:
                atual["Vigencia Max"] = row.get("Vigencia Max") or row["Vigência Final"]
        if not atual.get("Link Contratos") and row.get("Link Contratos"):
            atual["Link Contratos"] = row["Link Contratos"]
        if (not atual.get("Objeto") or len(str(row.get("Objeto") or "")) > len(str(atual.get("Objeto") or ""))) and row.get("Objeto"):
            atual["Objeto"] = row["Objeto"]

    # Executa SIASGnet + 1_consultarARP em paralelo por exercício selecionado
    resultados_siasg: List[Dict] = []
    resultados_api: List[Dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(2, 2 * len(anos_validos)))) as ex:
        futs_siasg = {ex.submit(_extrair_pregoes_siasgnet_por_ano, uasg, ano): ano for ano in anos_validos}
        futs_api = {ex.submit(extrair_pregoes_por_ano, _get_thread_session(), uasg, ano): ano for ano in anos_validos}

        for fut in futs_siasg:
            try:
                resultados_siasg.extend(fut.result() or [])
            except Exception as e:
                erros.append(f"SIASGnet ({futs_siasg[fut]}): {str(e)}")

        for fut in futs_api:
            try:
                resultados_api.extend(fut.result() or [])
            except Exception as e:
                erros.append(f"API ({futs_api[fut]}): {str(e)}")

    # 1) Base SIASGnet (todos os pregões/concorrências da UASG)
    for row_s in resultados_siasg:
        _mesclar_linha(row_s)

    # 2) Enriquecimento e complemento com API 1_consultarARP (Atas, PNCP, vigências e eventuais dispensas/inexigibilidades)
    for row_a in resultados_api:
        _mesclar_linha(row_a)

    todos_dados = list(todos_por_chave.values())
    if not todos_dados and erros:
        return pd.DataFrame(), f"Falha na consulta dos pregões: {'; '.join(erros)}"

    df = pd.DataFrame(todos_dados)
    if not df.empty:
        df.drop_duplicates(subset=["UASG", "Nº da Licitação"], inplace=True)
        df.sort_values(by=["Ano", "Nº da Licitação"], ascending=[False, False], inplace=True)

    return df, None

def _normalizar_unidade_siasg(unid_raw: str, tipo_item: str = "Material") -> str:
    u = str(unid_raw or "").strip()
    if not u:
        return "SV" if str(tipo_item or "").lower().startswith("serv") else "UN"
    if u.lower() == "unidade":
        return "UN"
    return u

def _descobrir_atas_pncp(session: requests.Session, link_compra_pncp: str) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Consulta a API pública do PNCP para descobrir todas as Atas da compra (inclusive as ainda não sincronizadas no modulo-arp)."""
    links_extra: Dict[str, str] = {}
    pncp_extra: Dict[str, str] = {}
    if not link_compra_pncp:
        return links_extra, pncp_extra
    m = re.search(r"/editais/(\d+)/(\d{4})/(\d+)", str(link_compra_pncp))
    if not m:
        return links_extra, pncp_extra
    cnpj_org, ano_pncp, seq_pncp = m.group(1), m.group(2), m.group(3)
    try:
        seq_norm = str(int(seq_pncp))
    except Exception:
        seq_norm = seq_pncp
    try:
        url = f"https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj_org}/compras/{ano_pncp}/{seq_pncp}/atas"
        r = session.get(url, params={"pagina": 1, "tamanhoPagina": 100}, headers=HEADERS_API, timeout=12)
        if not r.ok or not r.text:
            return links_extra, pncp_extra
        payload = r.json()
        atas_list = payload.get("data", payload) if isinstance(payload, dict) else payload
        if not isinstance(atas_list, list):
            return links_extra, pncp_extra
        for a in atas_list:
            if not isinstance(a, dict) or a.get("cancelado") is True:
                continue
            num_a = str(a.get("numeroAtaRegistroPreco") or "").strip()
            ano_a = str(a.get("anoAta") or "").strip()
            pid = str(a.get("numeroControlePNCP") or "").strip()
            seq_a = str(a.get("sequencialAta") or "").strip()
            if not num_a or not ano_a:
                continue
            num_a_pad = num_a.zfill(5) if num_a.isdigit() else num_a
            ata_key = f"{num_a_pad}/{ano_a}"
            if pid:
                pncp_extra[ata_key] = pid
            if seq_a:
                links_extra[ata_key] = f"https://pncp.gov.br/app/atas/{cnpj_org}/{ano_pncp}/{seq_norm}/{seq_a}"
    except Exception:
        pass
    return links_extra, pncp_extra

def _parsear_item_siasg_html(html: str, uasg_clean: str) -> Dict:
    """Extrai descrição detalhada, fornecedores (ou deserto), quantidades da UASG e limites de adesão de visualizarItemSRP.do."""
    from bs4 import BeautifulSoup
    sp = BeautifulSoup(html, "html.parser")
    inps = {i.get("name"): (i.get("value") or "").strip() for i in sp.find_all("input") if i.get("name")}

    ta = sp.find("textarea")
    desc_det = ta.get_text(" ", strip=True) if ta else ""
    unid_forn = inps.get("cabecalhoItemSRP.unidadeFornecimento", "")
    homol_geral = converter_para_float(inps.get("itemAtaSRP.informacoesSIASG.quantidadeHomolgadaItem", "0"))
    qtd_total_pub = converter_para_float(inps.get("cabecalhoItemSRP.quantidadeTotal", "0"))

    # 1) Fornecedores do Item (tabela ou JS selecionarFornecedor)
    forn_puro = ""
    cnpj_puro = ""
    qtd_hom_forn = 0.0
    vlr_unit = 0.0
    tem_fornecedor = False

    for tbl in sp.find_all("table"):
        ths = [th.get_text(" ", strip=True) for th in tbl.find_all("th")]
        if any("Fornecedor" in th for th in ths) and any("Classifica" in th for th in ths):
            cand_rows = []
            for tr in tbl.find_all("tr")[1:]:
                tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
                if not tds or len(tds) < 6:
                    continue
                if any("Nenhum registro" in c for c in tds):
                    continue
                cand_rows.append(tds)
            if cand_rows:
                # Prioriza linha com quantidade homologada > 0
                escolhida = None
                for r_tds in cand_rows:
                    if converter_para_float(r_tds[3]) > 0:
                        escolhida = r_tds
                        break
                if escolhida is None:
                    escolhida = cand_rows[0]

                forn_cell = escolhida[1]
                m_cnpj = re.search(r"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})", forn_cell)
                if m_cnpj:
                    cnpj_puro = formatar_cnpj(m_cnpj.group(1))
                    resto = re.sub(r"^\s*\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\s*[-–]?\s*", "", forn_cell).strip()
                    forn_puro = resto
                else:
                    forn_puro = forn_cell.strip()

                qtd_hom_forn = converter_para_float(escolhida[3])
                vlr_homol = converter_para_float(escolhida[5]) if len(escolhida) > 5 else 0.0
                vlr_reneg = converter_para_float(escolhida[6]) if len(escolhida) > 6 and escolhida[6] not in ("-", "") else 0.0
                vlr_unit = vlr_reneg if vlr_reneg > 0 else vlr_homol
                if forn_puro or cnpj_puro:
                    tem_fornecedor = True
            break

    # Fallback regex em selecionarFornecedor({...}) se tabela vier vazia ou incompleta
    if not tem_fornecedor:
        m_sf = re.search(r"selecionarFornecedor\(\{([^}]+)\}\)", html, re.S)
        if m_sf:
            bloco = m_sf.group(1)
            def _ext_js(campo: str) -> str:
                mj = re.search(rf"{campo}\s*:\s*'([^']*)'", bloco)
                return mj.group(1).strip() if mj else ""
            ident = _ext_js("identificacao")
            ffmt = _ext_js("fornecedorFormatado")
            qh = converter_para_float(_ext_js("quantidadeHomologada"))
            vh = converter_para_float(_ext_js("valorHomologadoUnitario"))
            vr = converter_para_float(_ext_js("valorRenegociadoUnitario"))
            if ident or ffmt:
                tem_fornecedor = True
                cnpj_puro = formatar_cnpj(ident) if ident else ""
                forn_puro = re.sub(r"^\s*\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\s*[-–]?\s*", "", ffmt).strip()
                qtd_hom_forn = qh
                vlr_unit = vr if vr > 0 else vh

    deserto = (not tem_fornecedor) or (homol_geral <= 0 and qtd_hom_forn <= 0)

    # 2) Tabela UASGs Participantes (para quantidade específica da UASG pesquisada)
    qtd_reg_uasg = None
    qtd_emp_uasg = 0.0
    if not deserto:
        for tbl in sp.find_all("table"):
            ths = [th.get_text(" ", strip=True) for th in tbl.find_all("th")]
            if "UASG" in ths and "Quantidade Homologada" in ths:
                idx_u = ths.index("UASG")
                idx_tp = ths.index("Tipo") if "Tipo" in ths else 1
                idx_qh = ths.index("Quantidade Homologada")
                idx_qe = ths.index("Quantidade Empenhada") if "Quantidade Empenhada" in ths else -1
                ger_row = None
                for tr in tbl.find_all("tr")[1:]:
                    tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
                    if len(tds) <= idx_qh or any("Nenhum registro" in c for c in tds):
                        continue
                    u_txt = tds[idx_u]
                    tp_txt = tds[idx_tp] if idx_tp < len(tds) else ""
                    if re.search(rf"\b{re.escape(uasg_clean)}\b", u_txt):
                        qtd_reg_uasg = converter_para_float(tds[idx_qh])
                        if idx_qe != -1 and idx_qe < len(tds):
                            qtd_emp_uasg = converter_para_float(tds[idx_qe])
                        break
                    if ger_row is None and "gerenciadora" in tp_txt.lower() and "não" not in tp_txt.lower():
                        ger_row = tds
                if qtd_reg_uasg is None and ger_row is not None:
                    qtd_reg_uasg = converter_para_float(ger_row[idx_qh])
                    if idx_qe != -1 and idx_qe < len(ger_row):
                        qtd_emp_uasg = converter_para_float(ger_row[idx_qe])
                break

        if qtd_reg_uasg is None:
            qtd_reg_uasg = homol_geral if homol_geral > 0 else (qtd_hom_forn if qtd_hom_forn > 0 else qtd_total_pub)

        # Garantir consistência com teto homologado
        if homol_geral > 0 and qtd_reg_uasg > homol_geral:
            qtd_reg_uasg = homol_geral

    limite_adesao = converter_para_float(inps.get("itemAtaSRP.quantidadeMaximaParaAdesoes", "0"))
    saldo_adesao = converter_para_float(inps.get("itemAtaSRP.saldoDisponivelAdesao", "0"))
    aprovado_adesao = converter_para_float(inps.get("itemAtaSRP.quantitativoAdesao.quantidadeAutorizada", "0"))

    return {
        "desc_det": desc_det,
        "unidade": unid_forn,
        "deserto": deserto,
        "forn_puro": "" if deserto else forn_puro,
        "cnpj_puro": "" if deserto else cnpj_puro,
        "vlr_unit": 0.0 if deserto else vlr_unit,
        "qtd_reg": 0.0 if deserto else max(0.0, qtd_reg_uasg or 0.0),
        "qtd_emp": 0.0 if deserto else max(0.0, qtd_emp_uasg),
        "limite_adesao": 0.0 if deserto else max(0.0, limite_adesao),
        "saldo_adesao": 0.0 if deserto else max(0.0, saldo_adesao),
        "aprovado_adesao": 0.0 if deserto else max(0.0, aprovado_adesao),
    }

def _buscar_lista_itens_siasgnet(
    uasg_clean: str,
    num_compra_clean: str,
    ano_compra_clean: str,
    modalidade_cod: str = "5"
) -> List[Dict]:
    """Busca rápida da lista completa de itens do pregão (paginada) no SIASGnet Atas SRP (sem detalhar ainda)."""
    from bs4 import BeautifulSoup
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    sess = _criar_sessao_http()
    itens_detectados: List[Dict] = []
    vistos = set()

    def _parsear_pagina(html: str) -> int:
        sp = BeautifulSoup(html, "html.parser")
        tbl = sp.find("table", id="item") or sp.find("table", class_="displaytag")
        if not tbl:
            return 1
        for tr in tbl.find_all("tr")[1:]:
            tds = tr.find_all("td")
            if len(tds) < 5:
                continue
            num_item = tds[0].get_text(strip=True)
            item_norm = _norm_item_num(num_item)
            if not item_norm or item_norm in vistos:
                continue
            tipo_item = tds[1].get_text(strip=True) or "Material"
            desc_item = tds[2].get_text(strip=True)
            qtd_item = tds[3].get_text(strip=True)
            unidade = tds[4].get_text(strip=True)
            cod_siasg = ""
            a_tag = tds[-1].find("a")
            if a_tag and a_tag.get("href"):
                m_cod = re.search(r"(\d+)", a_tag["href"])
                if m_cod:
                    cod_siasg = m_cod.group(1)
            vistos.add(item_norm)
            itens_detectados.append({
                "Item": item_norm,
                "Tipo": tipo_item,
                "Descrição": desc_item,
                "Qtd SIASG": qtd_item,
                "Unidade": unidade,
                "cod_siasg": cod_siasg,
            })
        pags = re.findall(r"numeroPagina=(\d+)", html)
        return max([int(p) for p in pags], default=1)

    try:
        mod = str(modalidade_cod or "5").strip()
        if mod.isdigit():
            mod = str(int(mod))
        url_p1 = (
            f"{URL_ITENS_SIASG}?method=iniciar"
            f"&parametro.identificacaoCompra.numeroUasg={uasg_clean}"
            f"&parametro.identificacaoCompra.modalidadeCompra={mod}"
            f"&parametro.identificacaoCompra.numeroCompra={num_compra_clean}"
            f"&parametro.identificacaoCompra.anoCompra={ano_compra_clean}"
        )
        r1 = sess.get(url_p1, headers=HEADERS_HTTP, verify=False, timeout=18)
        if not r1.ok:
            return []
        max_pags = _parsear_pagina(r1.text)
        for p in range(2, max_pags + 1):
            url_p = (
                f"{URL_ITENS_SIASG}?parametro.identificacaoCompra.anoCompra={ano_compra_clean}"
                f"&numeroPagina={p}&parametro.identificacaoCompra.numeroUasg={uasg_clean}"
                f"&parametro.identificacaoCompra.modalidadeCompra={mod}"
                f"&method=consultarPorFiltro&parametro.identificacaoCompra.numeroCompra={num_compra_clean}"
            )
            rp = sess.get(url_p, headers=HEADERS_HTTP, verify=False, timeout=15)
            if rp.ok:
                _parsear_pagina(rp.text)
    except Exception:
        return []

    itens_detectados.sort(key=lambda x: int(x["Item"]) if str(x["Item"]).isdigit() else 999999)
    return itens_detectados

def _detalhar_itens_siasgnet(itens_base: List[Dict], uasg_clean: str) -> Dict[str, Dict]:
    """Consulta visualizarItemSRP.do em paralelo SOMENTE para os itens que precisam de verificação de fornecedor/deserto."""
    if not itens_base:
        return {}
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def _detalhar_item(it: Dict) -> Dict:
        cod = it.get("cod_siasg", "")
        det = {
            "desc_det": "",
            "unidade": it.get("Unidade", ""),
            "deserto": False,
            "forn_puro": "",
            "cnpj_puro": "",
            "vlr_unit": 0.0,
            "qtd_reg": converter_para_float(it.get("Qtd SIASG", "0")),
            "qtd_emp": 0.0,
            "limite_adesao": 0.0,
            "saldo_adesao": 0.0,
            "aprovado_adesao": 0.0,
            "detalhe_ok": False,
        }
        if cod:
            try:
                ts = _get_thread_session()
                rv = ts.get(
                    f"{URL_VISUALIZAR_ITEM_SIASG}?method=iniciar&itemAtaSRP.codigoItemAtaSRP={cod}",
                    headers=HEADERS_HTTP,
                    verify=False,
                    timeout=18,
                )
                if rv.ok and rv.text:
                    parsed = _parsear_item_siasg_html(rv.text, uasg_clean)
                    det.update(parsed)
                    det["detalhe_ok"] = True
            except Exception:
                pass
        return {**it, **det}

    max_w = min(12, max(1, len(itens_base)))
    mapa_det: Dict[str, Dict] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_w) as ex:
        for res_it in ex.map(_detalhar_item, itens_base):
            mapa_det[res_it["Item"]] = res_it
    return mapa_det

def buscar_itens_com_saldo_real(
    uasg: str,
    num_compra: str,
    ano_compra: str,
    vig_min: Optional[str] = None,
    vig_max: Optional[str] = None,
    atas_conhecidas: Optional[List[str]] = None,
    ata_links_map: Optional[Dict[str, str]] = None,
    ata_pncp_map: Optional[Dict[str, str]] = None,
    modalidade_compra: str = "5",
    link_compra_pncp: Optional[str] = None,
    diagnostico_out: Optional[Dict] = None
) -> List[Dict]:
    """
    Fluxo Híbrido (SIASGnet -> API Dados Abertos Compras.gov.br + PNCP):
    1) Puxa do SIASGnet 100% dos itens do pregão (incluindo fornecedor, valores, quantidades e identificação de itens desertos/fracassados).
    2) Consulta em paralelo a API Dados Abertos Compras.gov.br (2_consultarARPItem, 2.1_consultarARPItem_Id, 4_consultarEmpenhosSaldoItem,
       3_consultarUnidadesItem, 5_consultarAdesoesItem) + PNCP para obter Atas oficiais, empenhos SIAFI e saldos remanescentes reais.
    """
    uasg_clean = re.sub(r"\D", "", str(uasg or "").strip()) or str(uasg or "").strip()
    num_compra_clean = str(num_compra or "").strip()
    ano_compra_clean = str(ano_compra or "").strip()
    links_map = dict(ata_links_map or {})
    pncp_map = dict(ata_pncp_map or {})

    ano_int = int(ano_compra_clean) if ano_compra_clean.isdigit() else datetime.datetime.now().year
    vig_min_q = (vig_min or "").strip()[:10] or f"{ano_int}-01-01"
    vig_max_q = (vig_max or "").strip()[:10] or f"{max(ano_int + 2, datetime.datetime.now().year + 1)}-12-31"
    if vig_max_q < vig_min_q:
        vig_max_q = f"{max(ano_int + 2, datetime.datetime.now().year + 1)}-12-31"

    em_streamlit = _tem_contexto_streamlit()
    prog_bar = st.progress(0.0) if em_streamlit else None
    status_txt = st.empty() if em_streamlit else None

    def _atualizar_ui(pct: float, msg: str) -> None:
        if em_streamlit:
            try:
                if prog_bar is not None:
                    prog_bar.progress(min(1.0, max(0.0, pct)))
                if status_txt is not None:
                    status_txt.text(msg)
            except Exception:
                pass

    def _limpar_ui() -> None:
        if em_streamlit:
            try:
                if status_txt is not None:
                    status_txt.empty()
                if prog_bar is not None:
                    prog_bar.empty()
            except Exception:
                pass

    def _fetch_endpoint1_compra() -> List[Dict]:
        sess = _get_thread_session()
        params1 = {
            "codigoUnidadeGerenciadora": uasg_clean,
            "numeroCompra": num_compra_clean,
            "dataVigenciaInicialMin": vig_min_q,
            "dataVigenciaInicialMax": vig_max_q,
            "tamanhoPagina": 500,
        }
        rows1, _ = _arp_get_paginado(sess, URL_ARP_CONSULTA, params1, timeout=15)
        return rows1

    def _fetch_endpoint2(incluir_num_compra: bool = True) -> Tuple[List[Dict], Optional[str]]:
        sess = _get_thread_session()
        params2 = {
            "codigoUnidadeGerenciadora": uasg_clean,
            "dataVigenciaInicialMin": vig_min_q,
            "dataVigenciaInicialMax": vig_max_q,
            "tamanhoPagina": 500,
        }
        if incluir_num_compra and num_compra_clean:
            params2["numeroCompra"] = num_compra_clean
        return _arp_get_paginado(sess, URL_ARP_ITENS, params2, timeout=18)

    def _fetch_endpoint2_1_pncp(pncp_ata_id: str) -> Tuple[List[Dict], Optional[str]]:
        sess = _get_thread_session()
        return _arp_get_paginado(
            sess,
            URL_ARP_ITENS_ID,
            {"numeroControlePncpAta": pncp_ata_id},
            timeout=18,
        )

    def _fetch_endpoint4_ata(num_ata: str) -> Tuple[str, List[Dict], Optional[str]]:
        time.sleep(0.05)
        sess = _get_thread_session()
        rows, err = _arp_get_paginado(
            sess,
            URL_ARP_EMPENHOS_SALDO,
            {
                "numeroAta": num_ata,
                "unidadeGerenciadora": uasg_clean,
                "tamanhoPagina": 500,
            },
            timeout=18,
        )
        return num_ata, rows, err

    def _fetch_endpoint3_item(num_ata: str, num_item_raw: str) -> Tuple[List[Dict], Optional[str]]:
        sess = _get_thread_session()
        rows, err = _arp_get_paginado(
            sess,
            URL_ARP_UNIDADES_ITEM,
            {
                "numeroAta": num_ata,
                "unidadeGerenciadora": uasg_clean,
                "numeroItem": num_item_raw,
                "tamanhoPagina": 500,
            },
            timeout=18,
        )
        return rows, err

    def _fetch_endpoint5_item(num_ata: str, num_item_raw: str) -> List[Dict]:
        sess = _get_thread_session()
        rows, _ = _arp_get_paginado(
            sess,
            URL_ARP_ADESOES_ITEM,
            {
                "numeroAta": num_ata,
                "unidadeGerenciadora": uasg_clean,
                "numeroItem": num_item_raw,
                "tamanhoPagina": 500,
            },
            timeout=18,
        )
        return rows

    try:
        _atualizar_ui(0.05, f"Listando itens no SIASGnet e consultando API Compras.gov.br ({num_compra_clean}/{ano_compra_clean})...")

        # 1) Em paralelo: lista rápida de todos os itens no SIASGnet + PNCP Atas + Endpoint 2 (ARP) (+ EP1 se necessário)
        atas_set_ini = {str(a).strip() for a in (atas_conhecidas or []) if str(a).strip()}

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pre_ex:
            fut_siasg_lista = pre_ex.submit(
                _buscar_lista_itens_siasgnet,
                uasg_clean,
                num_compra_clean,
                ano_compra_clean,
                modalidade_compra,
            )
            fut_pncp = pre_ex.submit(_descobrir_atas_pncp, _get_thread_session(), link_compra_pncp or "") if link_compra_pncp else None
            fut_ep1_rede = pre_ex.submit(_fetch_endpoint1_compra) if (not atas_set_ini and not link_compra_pncp) else None
            fut_ep2 = pre_ex.submit(_fetch_endpoint2, True)

            if fut_ep1_rede is not None:
                try:
                    for reg1 in (fut_ep1_rede.result() or []):
                        if reg1.get("ataExcluido") is True:
                            continue
                        n_ata1 = str(reg1.get("numeroAtaRegistroPreco") or "").strip()
                        l_ata1 = str(reg1.get("linkAtaPNCP") or "").strip()
                        p_ata1 = str(reg1.get("numeroControlePncpAta") or "").strip()
                        l_comp1 = str(reg1.get("linkCompraPNCP") or "").strip()
                        if n_ata1:
                            atas_set_ini.add(n_ata1)
                            if l_ata1:
                                links_map.setdefault(n_ata1, l_ata1)
                            if p_ata1:
                                pncp_map.setdefault(n_ata1, p_ata1)
                        if l_comp1 and not link_compra_pncp:
                            link_compra_pncp = l_comp1
                except Exception:
                    pass

            if fut_pncp is not None:
                try:
                    ext_links, ext_pncp = fut_pncp.result()
                    for k_a, v_l in ext_links.items():
                        links_map.setdefault(k_a, v_l)
                        atas_set_ini.add(k_a)
                    for k_a, v_p in ext_pncp.items():
                        pncp_map.setdefault(k_a, v_p)
                        atas_set_ini.add(k_a)
                except Exception:
                    pass
            elif link_compra_pncp and not atas_set_ini:
                try:
                    ext_links, ext_pncp = _descobrir_atas_pncp(_get_thread_session(), link_compra_pncp)
                    for k_a, v_l in ext_links.items():
                        links_map.setdefault(k_a, v_l)
                        atas_set_ini.add(k_a)
                    for k_a, v_p in ext_pncp.items():
                        pncp_map.setdefault(k_a, v_p)
                        atas_set_ini.add(k_a)
                except Exception:
                    pass

            rows_ep2, erro_ep2 = fut_ep2.result()
            itens_siasg_lista = fut_siasg_lista.result()

        atas_iniciais = sorted(atas_set_ini)
        empenhos_por_ata: Dict[str, List[Dict]] = {}
        ep4_erros: Dict[str, str] = {}
        itens_api: List[Dict] = []
        if rows_ep2:
            itens_api.extend(rows_ep2)

        _atualizar_ui(0.25, "Detalhando itens no SIASGnet e cruzando empenhos reais no Compras.gov.br...")

        # Dispara detalhamento completo no SIASGnet (fornecedor/deserto/adesões, ~5-9s sem 429)
        # EM PARALELO com EP4 (por Ata, cadenciado para evitar 429), EP2.1 (PNCP) e fallback EP2!
        mapa_det_siasg: Dict[str, Dict] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as par_ex:
            fut_det_all = par_ex.submit(_detalhar_itens_siasgnet, itens_siasg_lista, uasg_clean) if itens_siasg_lista else None

            # Wave 1A-extra: consultar Endpoint 4 (4_consultarEmpenhosSaldoItem) com max_workers=3 para não disparar 429 no APIM
            if atas_iniciais:
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, len(atas_iniciais))) as executor:
                    for ata_res, rows_ep4, err_ep4 in executor.map(_fetch_endpoint4_ata, atas_iniciais):
                        if err_ep4 is None:
                            empenhos_por_ata[ata_res] = rows_ep4
                            ep4_erros.pop(ata_res, None)
                        else:
                            ep4_erros[ata_res] = err_ep4

            # Wave 1B: atas descobertas via PNCP ou sem itens no EP2 -> 2.1_consultarARPItem_Id
            atas_com_itens = {
                str(it.get("numeroAtaRegistroPreco") or "").strip()
                for it in itens_api
                if it.get("itemExcluido") is not True
            }
            atas_sem_itens = [a for a in atas_iniciais if a not in atas_com_itens]
            pncp_faltantes = sorted({str(pncp_map.get(a) or "").strip() for a in atas_sem_itens if str(pncp_map.get(a) or "").strip()})
            if pncp_faltantes:
                with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, len(pncp_faltantes))) as executor:
                    futs_ep2_1 = [executor.submit(_fetch_endpoint2_1_pncp, pid) for pid in pncp_faltantes]
                    for fut21 in concurrent.futures.as_completed(futs_ep2_1):
                        try:
                            rows21, err21 = fut21.result()
                            if rows21:
                                itens_api.extend(rows21)
                            elif err21 and not erro_ep2:
                                erro_ep2 = err21
                        except Exception:
                            pass

            # Wave 1C (fallback): atas originais ainda sem itens e sem PNCP ID -> 2_consultarARPItem sem filtro numeroCompra
            atas_com_itens = {
                str(it.get("numeroAtaRegistroPreco") or "").strip()
                for it in itens_api
                if it.get("itemExcluido") is not True
            }
            atas_originais_sem_itens = [
                a for a in (atas_conhecidas or [])
                if str(a).strip() and str(a).strip() not in atas_com_itens
            ]
            if atas_originais_sem_itens:
                rows_fallback, err_fb = _fetch_endpoint2(incluir_num_compra=False)
                if rows_fallback:
                    atas_alvo_set = {str(a).strip() for a in atas_originais_sem_itens}
                    for it_fb in rows_fallback:
                        if str(it_fb.get("numeroAtaRegistroPreco") or "").strip() in atas_alvo_set:
                            itens_api.append(it_fb)
                elif err_fb and not erro_ep2:
                    erro_ep2 = err_fb

            if fut_det_all is not None:
                mapa_det_siasg = fut_det_all.result() or {}

        if erro_ep2 and not itens_api and not itens_siasg_lista:
            _limpar_ui()
            if em_streamlit:
                st.error(f"Erro ao consultar itens na API Compras.gov.br: {erro_ep2}")
            return []

        # Filtrar e deduplicar itens válidos da API ARP por (numeroAtaRegistroPreco, numeroItem_norm)
        itens_api_filtrados: List[Dict] = []
        chaves_vistas = set()
        atas_iniciais_set = set(atas_iniciais)
        for it in itens_api:
            if it.get("itemExcluido") is True:
                continue
            ata_it = str(it.get("numeroAtaRegistroPreco") or "").strip()
            it_ano = str(it.get("anoCompra") or "").strip()
            if ano_compra_clean and it_ano and it_ano != ano_compra_clean and ata_it not in atas_iniciais_set:
                continue
            item_norm = _norm_item_num(it.get("numeroItem"))
            if not item_norm:
                continue
            chave_cruzamento = (ata_it, item_norm)
            if chave_cruzamento in chaves_vistas:
                continue
            chaves_vistas.add(chave_cruzamento)
            itens_api_filtrados.append(it)

        if not itens_siasg_lista and not itens_api_filtrados:
            _limpar_ui()
            return []

        # Buscar Endpoint 4 para eventuais atas novas descobertas no EP2/2.1
        atas_descobertas = sorted({
            str(it.get("numeroAtaRegistroPreco") or "").strip()
            for it in itens_api_filtrados
            if str(it.get("numeroAtaRegistroPreco") or "").strip()
        })
        atas_faltantes = [a for a in atas_descobertas if a not in empenhos_por_ata and a not in ep4_erros]
        if atas_faltantes:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, len(atas_faltantes))) as executor:
                for ata_res, rows_ep4, err_ep4 in executor.map(_fetch_endpoint4_ata, atas_faltantes):
                    if err_ep4 is None:
                        empenhos_por_ata[ata_res] = rows_ep4
                        ep4_erros.pop(ata_res, None)
                    else:
                        ep4_erros[ata_res] = err_ep4

        # Nova tentativa cadenciada SOMENTE nas atas que falharam (429/Timeout) antes de prosseguir
        if ep4_erros:
            _atualizar_ui(0.75, f"API Compras.gov.br oscilou em {len(ep4_erros)} ata(s); repetindo consulta de empenhos...")
            time.sleep(2.0)
            atas_retry = sorted(ep4_erros.keys())
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(2, len(atas_retry))) as executor:
                for ata_res, rows_ep4, err_ep4 in executor.map(_fetch_endpoint4_ata, atas_retry):
                    if err_ep4 is None:
                        empenhos_por_ata[ata_res] = rows_ep4
                        ep4_erros.pop(ata_res, None)
                    else:
                        ep4_erros[ata_res] = err_ep4

        # Fallback EP3 pontual caso alguma ata ainda tenha falhado no EP4 (ex.: timeout/500 específico do endpoint 4)
        ep3_cache: Dict[Tuple[str, str], Optional[Dict]] = {}
        if ep4_erros:
            alvos_fb = [
                it for it in itens_api_filtrados
                if str(it.get("numeroAtaRegistroPreco") or "").strip() in ep4_erros
                and str(it.get("numeroItem") or "").strip()
            ]
            if 1 <= len(alvos_fb) <= 20:
                _atualizar_ui(0.79, f"Consultando saldos via fallback (EP3) em {len(alvos_fb)} item(ns)...")
                atas_fb_itens: Dict[str, List[bool]] = {}
                def _run_ep3_fb(it_fb: Dict) -> Tuple[str, str, Optional[Dict], bool]:
                    a_fb = str(it_fb.get("numeroAtaRegistroPreco") or "").strip()
                    i_raw = str(it_fb.get("numeroItem") or "").strip()
                    i_norm = _norm_item_num(i_raw)
                    rows_u, err_u = _fetch_endpoint3_item(a_fb, i_raw)
                    if err_u is not None:
                        return a_fb, i_norm, None, False
                    escolhido_u = None
                    for ru in rows_u:
                        if str(ru.get("codigoUnidade") or "").strip() == uasg_clean:
                            escolhido_u = ru
                            break
                    if escolhido_u is None:
                        for ru in rows_u:
                            if str(ru.get("tipoUnidade") or "").strip().upper() == "GERENCIADORA" and not str(ru.get("codigoUnidade") or "").strip():
                                escolhido_u = ru
                                break
                    return a_fb, i_norm, escolhido_u, True

                with concurrent.futures.ThreadPoolExecutor(max_workers=min(2, len(alvos_fb))) as ex3:
                    for a_fb, i_norm, u_row, ok_u in ex3.map(_run_ep3_fb, alvos_fb):
                        atas_fb_itens.setdefault(a_fb, []).append(ok_u)
                        if ok_u and u_row is not None:
                            ep3_cache[(a_fb, i_norm)] = u_row
                for a_fb, flags in atas_fb_itens.items():
                    if flags and all(flags):
                        ep4_erros.pop(a_fb, None)

        # Indexar Endpoint 4 APENAS para a UASG pesquisada (nunca herdar empenho de UASG participante)
        mapa_empenhos: Dict[Tuple[str, str], Dict] = {}
        mapa_empenhos_por_item: Dict[str, List[Tuple[str, Dict]]] = {}
        for ata_k, rows_ep4 in empenhos_por_ata.items():
            candidatos_por_item: Dict[str, List[Dict]] = {}
            for r4 in rows_ep4:
                n_norm = _norm_item_num(r4.get("numeroItem"))
                if not n_norm:
                    continue
                candidatos_por_item.setdefault(n_norm, []).append(r4)

            for n_norm, cand_list in candidatos_por_item.items():
                escolhido = None
                for r4 in cand_list:
                    unid_str = str(r4.get("unidade") or "")
                    if re.search(rf"\b{re.escape(uasg_clean)}\b", unid_str):
                        escolhido = r4
                        break
                if escolhido is None:
                    for r4 in cand_list:
                        unid_str = str(r4.get("unidade") or "").strip()
                        if str(r4.get("tipo") or "").strip().upper() == "GERENCIADORA" and not re.match(r"^\d{6}\b", unid_str):
                            escolhido = r4
                            break
                if escolhido is not None:
                    mapa_empenhos[(ata_k, n_norm)] = escolhido
                    mapa_empenhos_por_item.setdefault(n_norm, []).append((ata_k, escolhido))

        # Indexar itens ARP por numeroItem_norm para cruzamento direto com SIASGnet
        mapa_arp_por_item: Dict[str, List[Dict]] = {}
        for it_a in itens_api_filtrados:
            n_norm = _norm_item_num(it_a.get("numeroItem"))
            if n_norm:
                mapa_arp_por_item.setdefault(n_norm, []).append(it_a)

        def _construir_item_arp(it: Dict, siasg_ref: Optional[Dict] = None, consultar_ep3: bool = False) -> Dict:
            ata_it = str(it.get("numeroAtaRegistroPreco") or "").strip()
            item_raw = str(it.get("numeroItem") or "").strip()
            item_norm = _norm_item_num(item_raw)
            chave = (ata_it, item_norm)

            row_u_alvo: Optional[Dict] = ep3_cache.get(chave)
            if row_u_alvo is None and consultar_ep3 and ata_it and item_raw:
                try:
                    rows_u, _ = _fetch_endpoint3_item(ata_it, item_raw)
                except Exception:
                    rows_u = []
                for ru in rows_u:
                    if str(ru.get("codigoUnidade") or "").strip() == uasg_clean:
                        row_u_alvo = ru
                        break
                if row_u_alvo is None:
                    for ru in rows_u:
                        if str(ru.get("tipoUnidade") or "").strip().upper() == "GERENCIADORA" and not str(ru.get("codigoUnidade") or "").strip():
                            row_u_alvo = ru
                            break

            row_ep4 = mapa_empenhos.get(chave)
            if row_ep4 is None:
                cands_ep4 = mapa_empenhos_por_item.get(item_norm, [])
                if len(cands_ep4) == 1 and (not ata_it or cands_ep4[0][0] == ata_it):
                    row_ep4 = cands_ep4[0][1]

            qtd_reg = 0.0
            if row_ep4 and row_ep4.get("quantidadeRegistrada") is not None:
                qtd_reg = float(row_ep4.get("quantidadeRegistrada") or 0.0)
            elif row_u_alvo and row_u_alvo.get("quantidadeRegistrada") is not None:
                qtd_reg = float(row_u_alvo.get("quantidadeRegistrada") or 0.0)
            elif siasg_ref and float(siasg_ref.get("qtd_reg") or 0.0) > 0:
                qtd_reg = float(siasg_ref.get("qtd_reg") or 0.0)
            else:
                v_venc = it.get("quantidadeHomologadaVencedor")
                v_item = it.get("quantidadeHomologadaItem")
                qtd_reg = float(v_venc if v_venc is not None else (v_item or 0.0))
                if qtd_reg <= 0 and siasg_ref:
                    qtd_reg = float(converter_para_float(siasg_ref.get("Qtd SIASG", "0")) or 0.0)
            qtd_reg = max(0.0, qtd_reg)

            empenhos_lista: List[str] = []
            if row_ep4:
                qtd_emp = max(0.0, float(row_ep4.get("quantidadeEmpenhada") or 0.0))
                sal_ep4 = row_ep4.get("saldoEmpenho")
                if sal_ep4 is not None:
                    saldo_emp = max(0.0, float(sal_ep4))
                else:
                    saldo_emp = max(0.0, qtd_reg - qtd_emp)

                if qtd_emp > 0:
                    unid_lbl = str(row_ep4.get("unidade") or f"UASG {uasg_clean}").strip()
                    empenhos_lista.append(
                        f"{unid_lbl}: Qtd Emp {_fmt_qtd_api(qtd_emp)} | Saldo {_fmt_qtd_api(saldo_emp)}"
                    )
            elif row_u_alvo and row_u_alvo.get("saldoRemanejamentoEmpenho") is not None:
                saldo_emp = max(0.0, float(row_u_alvo.get("saldoRemanejamentoEmpenho") or 0.0))
                qtd_emp = max(0.0, qtd_reg - saldo_emp)
                if qtd_emp > 0:
                    unid_lbl = f"{uasg_clean} - {str(row_u_alvo.get('nomeUnidade') or '').strip()}".strip(" -")
                    empenhos_lista.append(
                        f"{unid_lbl}: Qtd Emp {_fmt_qtd_api(qtd_emp)} | Saldo {_fmt_qtd_api(saldo_emp)}"
                    )
            elif siasg_ref and siasg_ref.get("detalhe_ok"):
                qtd_emp = max(0.0, float(siasg_ref.get("qtd_emp") or 0.0))
                saldo_emp = max(0.0, qtd_reg - qtd_emp)
            else:
                qtd_emp = max(0.0, float(it.get("quantidadeEmpenhada") or 0.0))
                saldo_emp = max(0.0, qtd_reg - qtd_emp)

            # Adesões (Carona): prioriza EP3 se consultado; caso contrário usa SIASGnet (que tem saldoDisponivelAdesao real) + maximoAdesao da API
            if row_u_alvo:
                limite_adesao = max(0.0, float(
                    row_u_alvo.get("qtdLimiteAdesao")
                    if row_u_alvo.get("qtdLimiteAdesao") is not None
                    else (row_u_alvo.get("qtdLimiteInformadoCompra") or it.get("maximoAdesao") or 0.0)
                ))
                saldo_adesao = max(0.0, float(
                    row_u_alvo.get("saldoAdesoes")
                    if row_u_alvo.get("saldoAdesoes") is not None
                    else limite_adesao
                ))
                aprovado_adesao = max(0.0, limite_adesao - saldo_adesao)
                aceita_flag = row_u_alvo.get("aceitaAdesao")
            elif siasg_ref and siasg_ref.get("detalhe_ok"):
                lim_s = max(0.0, float(siasg_ref.get("limite_adesao") or 0.0))
                lim_api = max(0.0, float(it.get("maximoAdesao") or 0.0))
                limite_adesao = lim_s if lim_s > 0 else lim_api
                aprovado_adesao = max(0.0, float(siasg_ref.get("aprovado_adesao") or 0.0))
                sal_s = float(siasg_ref.get("saldo_adesao") or 0.0)
                saldo_adesao = max(0.0, sal_s) if (lim_s > 0 or sal_s > 0) else max(0.0, limite_adesao - aprovado_adesao)
                if aprovado_adesao <= 0 and limite_adesao > saldo_adesao:
                    aprovado_adesao = max(0.0, limite_adesao - saldo_adesao)
                aceita_flag = (limite_adesao > 0 or saldo_adesao > 0)
            else:
                limite_adesao = max(0.0, float(it.get("maximoAdesao") or 0.0))
                saldo_adesao = limite_adesao
                aprovado_adesao = 0.0
                aceita_flag = limite_adesao > 0

            adesoes_lista: List[Dict] = []
            # Consulta Endpoint 5 SOMENTE nos itens que efetivamente possuem adesões aprovadas/consumidas (evita dezenas de chamadas)
            precisa_ep5 = bool(ata_it and item_raw and (aprovado_adesao > 0 or limite_adesao > saldo_adesao))
            if precisa_ep5:
                try:
                    rows_ep5 = _fetch_endpoint5_item(ata_it, item_raw)
                except Exception:
                    rows_ep5 = []
                soma_ep5 = 0.0
                for r5 in rows_ep5:
                    q_aprov = max(0.0, float(r5.get("quantidadeAprovadaAdesao") or 0.0))
                    if q_aprov > 0:
                        soma_ep5 += q_aprov
                        dt_ap = str(r5.get("dataAprovacaoAnalise") or "").strip()[:10]
                        adesoes_lista.append({
                            "Unidade Solicitante": str(r5.get("unidadeNaoParticipante") or "Não informada").strip(),
                            "Data Aprovação": dt_ap,
                            "Quantidade Aprovada": _fmt_qtd_api(q_aprov)
                        })
                if soma_ep5 > 0:
                    aprovado_adesao = soma_ep5
                    if row_u_alvo is None and not (siasg_ref and siasg_ref.get("detalhe_ok")):
                        saldo_adesao = max(0.0, limite_adesao - aprovado_adesao)

            aceita_adesao_str = "Sim" if (aceita_flag is True or limite_adesao > 0 or saldo_adesao > 0) else "Não"

            desc_bruta = str(it.get("descricaoItem") or "").strip()
            if not desc_bruta and siasg_ref:
                desc_bruta = str(siasg_ref.get("desc_det") or siasg_ref.get("Descrição") or "").strip()
            desc_limpa = limpar_descricao_ata(desc_bruta) or desc_bruta
            desc_curta = limpar_descricao_ata(str(siasg_ref.get("Descrição") or "")) if siasg_ref else desc_limpa

            cnpj_raw = str(it.get("niFornecedor") or "").strip()
            cnpj_dig = re.sub(r"\D", "", cnpj_raw)
            cnpj_puro = formatar_cnpj(cnpj_dig) if cnpj_dig else (siasg_ref.get("cnpj_puro", "") if siasg_ref else "")
            forn_puro = str(it.get("nomeRazaoSocialFornecedor") or "").strip() or (siasg_ref.get("forn_puro", "") if siasg_ref else "")

            if forn_puro and cnpj_puro and forn_puro != cnpj_puro:
                fornecedor_display = f"{forn_puro} ({cnpj_puro})"
            elif forn_puro:
                fornecedor_display = forn_puro
            elif cnpj_puro:
                fornecedor_display = cnpj_puro
            else:
                fornecedor_display = "Não informado"

            try:
                vlr_unit = float(it.get("valorUnitario") or 0.0)
            except Exception:
                vlr_unit = 0.0
            if vlr_unit <= 0 and siasg_ref:
                vlr_unit = float(siasg_ref.get("vlr_unit") or 0.0)

            tipo_item = str(it.get("tipoItem") or (siasg_ref.get("Tipo") if siasg_ref else "") or "Material").strip()
            unid_forn = _normalizar_unidade_siasg(
                it.get("unidadeFornecimento") or it.get("unidadeMedida") or (siasg_ref.get("unidade") if siasg_ref else ""),
                tipo_item
            )
            pdf_ata = links_map.get(ata_it, "") or ""

            return {
                "Item": item_norm,
                "Tipo": tipo_item,
                "Descrição": desc_limpa,
                "Descrição Curta SIASG": desc_curta or desc_limpa,
                "Unidade": unid_forn,
                "Qtd Registrada": _fmt_qtd_api(qtd_reg),
                "Qtd Empenhada": _fmt_qtd_api(qtd_emp),
                "Saldo p/ Empenho": _fmt_qtd_api(saldo_emp),
                "Qtd para Adesão": _fmt_qtd_api(limite_adesao),
                "Saldo para Adesão": _fmt_qtd_api(saldo_adesao),
                "Adesões Aprovadas": _fmt_qtd_api(aprovado_adesao),
                "Aceita Adesão": aceita_adesao_str,
                "adesoes_solicitacoes": adesoes_lista,
                "Ata Vinculada": ata_it or "Não identificada",
                "Fornecedor": fornecedor_display,
                "Fornecedor Puro": forn_puro,
                "CNPJ Puro": cnpj_puro,
                "Valor Unitário": vlr_unit,
                "Valor Unitario Sugerido": vlr_unit,
                "PDF da Ata": pdf_ata,
                "Empenhos": " | ".join(empenhos_lista) if empenhos_lista else "Nenhum",
                "empenhos_lista": empenhos_lista,
            }

        def _construir_item_siasg_only(s_it: Dict) -> Dict:
            item_norm = s_it["Item"]
            tipo_item = str(s_it.get("Tipo") or "Material").strip()
            desc_bruta = str(s_it.get("desc_det") or s_it.get("Descrição") or "").strip()
            desc_limpa = limpar_descricao_ata(desc_bruta) or desc_bruta
            desc_curta = limpar_descricao_ata(str(s_it.get("Descrição") or "")) or desc_limpa
            unid_forn = _normalizar_unidade_siasg(s_it.get("unidade") or s_it.get("Unidade") or "", tipo_item)

            if s_it.get("deserto"):
                return {
                    "Item": item_norm,
                    "Tipo": tipo_item,
                    "Descrição": desc_limpa,
                    "Descrição Curta SIASG": desc_curta,
                    "Unidade": unid_forn,
                    "Qtd Registrada": "0",
                    "Qtd Empenhada": "0",
                    "Saldo p/ Empenho": "0",
                    "Qtd para Adesão": "0",
                    "Saldo para Adesão": "0",
                    "Adesões Aprovadas": "0",
                    "Aceita Adesão": "Não",
                    "adesoes_solicitacoes": [],
                    "Ata Vinculada": "-",
                    "Fornecedor": "Deserto / Fracassado",
                    "Fornecedor Puro": "",
                    "CNPJ Puro": "",
                    "Valor Unitário": 0.0,
                    "Valor Unitario Sugerido": 0.0,
                    "PDF da Ata": "",
                    "Empenhos": "Nenhum",
                    "empenhos_lista": [],
                }

            # Item não deserto com fornecedor no SIASGnet (mas cuja Ata ainda não foi sincronizada na API ARP)
            qtd_reg = max(0.0, float(s_it.get("qtd_reg") or 0.0))
            qtd_emp = max(0.0, float(s_it.get("qtd_emp") or 0.0))
            saldo_emp = max(0.0, qtd_reg - qtd_emp)
            empenhos_lista: List[str] = []
            ata_vinculada = "Via SIASGnet (ARP pendente na API)"

            # Se por acaso Endpoint 4 trouxe empenho para esse item mesmo sem EP2:
            ep4_cands = mapa_empenhos_por_item.get(item_norm, [])
            if ep4_cands:
                ata_k4, r4 = ep4_cands[0]
                ata_vinculada = ata_k4 or ata_vinculada
                if r4.get("quantidadeRegistrada") is not None:
                    qtd_reg = max(0.0, float(r4.get("quantidadeRegistrada") or qtd_reg))
                qtd_emp = max(0.0, float(r4.get("quantidadeEmpenhada") or qtd_emp))
                sal4 = r4.get("saldoEmpenho")
                saldo_emp = max(0.0, float(sal4)) if sal4 is not None else max(0.0, qtd_reg - qtd_emp)
                if qtd_emp > 0:
                    unid_lbl = str(r4.get("unidade") or f"UASG {uasg_clean}").strip()
                    empenhos_lista.append(f"{unid_lbl}: Qtd Emp {_fmt_qtd_api(qtd_emp)} | Saldo {_fmt_qtd_api(saldo_emp)}")

            lim_ad = max(0.0, float(s_it.get("limite_adesao") or 0.0))
            sal_ad = max(0.0, float(s_it.get("saldo_adesao") or 0.0))
            aprov_ad = max(0.0, float(s_it.get("aprovado_adesao") or max(0.0, lim_ad - sal_ad)))
            aceita_ad = "Sim" if (lim_ad > 0 or sal_ad > 0) else "Não"

            forn_puro = str(s_it.get("forn_puro") or "").strip()
            cnpj_puro = str(s_it.get("cnpj_puro") or "").strip()
            if forn_puro and cnpj_puro and forn_puro != cnpj_puro:
                forn_disp = f"{forn_puro} ({cnpj_puro})"
            elif forn_puro:
                forn_disp = forn_puro
            elif cnpj_puro:
                forn_disp = cnpj_puro
            else:
                forn_disp = "Em apuração" if not s_it.get("detalhe_ok") else "Deserto / Fracassado"

            vlr_u = float(s_it.get("vlr_unit") or 0.0)
            pdf_ata = links_map.get(ata_vinculada, "") or ""

            return {
                "Item": item_norm,
                "Tipo": tipo_item,
                "Descrição": desc_limpa,
                "Descrição Curta SIASG": desc_curta,
                "Unidade": unid_forn,
                "Qtd Registrada": _fmt_qtd_api(qtd_reg),
                "Qtd Empenhada": _fmt_qtd_api(qtd_emp),
                "Saldo p/ Empenho": _fmt_qtd_api(saldo_emp),
                "Qtd para Adesão": _fmt_qtd_api(lim_ad),
                "Saldo para Adesão": _fmt_qtd_api(sal_ad),
                "Adesões Aprovadas": _fmt_qtd_api(aprov_ad),
                "Aceita Adesão": aceita_ad,
                "adesoes_solicitacoes": [],
                "Ata Vinculada": ata_vinculada,
                "Fornecedor": forn_disp,
                "Fornecedor Puro": forn_puro,
                "CNPJ Puro": cnpj_puro,
                "Valor Unitário": vlr_u,
                "Valor Unitario Sugerido": vlr_u,
                "PDF da Ata": pdf_ata,
                "Empenhos": " | ".join(empenhos_lista) if empenhos_lista else "Nenhum",
                "empenhos_lista": empenhos_lista,
            }

        # Consolidação final: une SIASGnet (100% dos itens + fornecedores/desertos + adesões) com ARP API (Atas/PNCP + EP4 SIAFI)
        _atualizar_ui(0.82, "Consolidando itens, saldos SIAFI e desertos...")

        tarefas_arp: List[Tuple[int, Dict, Optional[Dict]]] = []
        resultados_finais: List[Optional[Dict]] = []
        itens_cobertos_arp = set()

        if itens_siasg_lista:
            for s_base in itens_siasg_lista:
                n_norm = s_base["Item"]
                s_det = mapa_det_siasg.get(n_norm, s_base)
                cands_arp = mapa_arp_por_item.get(n_norm, [])
                if cands_arp:
                    for c_arp in cands_arp:
                        idx_pos = len(resultados_finais)
                        resultados_finais.append(None)
                        tarefas_arp.append((idx_pos, c_arp, s_det))
                    itens_cobertos_arp.add(n_norm)
                else:
                    resultados_finais.append(_construir_item_siasg_only(s_det))

            for it_a in sorted(itens_api_filtrados, key=lambda x: int(_norm_item_num(x.get("numeroItem"))) if _norm_item_num(x.get("numeroItem")).isdigit() else 999999):
                n_norm = _norm_item_num(it_a.get("numeroItem"))
                if n_norm and n_norm not in itens_cobertos_arp:
                    idx_pos = len(resultados_finais)
                    resultados_finais.append(None)
                    tarefas_arp.append((idx_pos, it_a, None))
                    itens_cobertos_arp.add(n_norm)
        else:
            itens_api_filtrados.sort(key=lambda x: (
                int(_norm_item_num(x.get("numeroItem"))) if _norm_item_num(x.get("numeroItem")).isdigit() else 999999,
                str(x.get("numeroAtaRegistroPreco") or "")
            ))
            for it_a in itens_api_filtrados:
                idx_pos = len(resultados_finais)
                resultados_finais.append(None)
                tarefas_arp.append((idx_pos, it_a, None))

        if tarefas_arp:
            # Só consulta EP3 item a item quando NÃO temos detalhe do SIASGnet e o pregão é pequeno (<= 15 itens), evitando rajadas 429
            usar_ep3_fallback = (len(tarefas_arp) <= 15) and not any(
                (s_ref is not None and s_ref.get("detalhe_ok")) for _, _, s_ref in tarefas_arp
            )
            max_w_cons = min(4, len(tarefas_arp))
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_w_cons) as executor:
                fut_to_pos = {
                    executor.submit(_construir_item_arp, arp_obj, s_ref, usar_ep3_fallback): (pos, s_ref)
                    for pos, arp_obj, s_ref in tarefas_arp
                }
                for fut in concurrent.futures.as_completed(fut_to_pos):
                    pos, s_ref = fut_to_pos[fut]
                    try:
                        res_item = fut.result()
                        if res_item:
                            resultados_finais[pos] = res_item
                    except Exception:
                        if s_ref is not None:
                            resultados_finais[pos] = _construir_item_siasg_only(s_ref)

        dados_finais = [r for r in resultados_finais if r is not None]
        dados_finais.sort(key=lambda x: int(x["Item"]) if str(x.get("Item", "")).isdigit() else 999999)

        if diagnostico_out is not None:
            atas_verificadas = set(empenhos_por_ata.keys())
            atas_totais_check = atas_verificadas | set(ep4_erros.keys())
            diagnostico_out.clear()
            diagnostico_out.update({
                "atas_total": len(atas_totais_check),
                "atas_ep4_ok": len(atas_verificadas),
                "atas_ep4_falhas": sorted(ep4_erros.keys()),
                "ep4_erros_detalhes": dict(ep4_erros),
                "ep2_erro": erro_ep2,
                "ep3_recuperados": len(ep3_cache),
                "itens_com_empenho": sum(1 for r in dados_finais if converter_para_float(r.get("Qtd Empenhada", "0")) > 0),
            })

        _limpar_ui()
        return dados_finais

    except Exception as e:
        _limpar_ui()
        if em_streamlit:
            st.error(f"Erro ao obter itens do pregão: {str(e)}")
        return []


# =====================================================================
# 5. GERADORES DE PLANILHAS COMPLETAS (OPENPYXL COM FORMATAÇÃO COMPLETA)
# =====================================================================
def gerar_planilha_nc_completa(nc_nome: str, dados_nc: dict, om_nome: str, secao_nome: str):
    itens = dados_nc.get("itens", [])
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        
        # ABA 1: RESUMO EXECUTIVO
        ws_resumo = wb.active
        ws_resumo.title = limpar_nome_aba("Resumo Executivo")
        ws_resumo.views.sheetView[0].showGridLines = True
        
        ws_resumo.merge_cells("A1:F1")
        ws_resumo["A1"] = f"RELATÓRIO GERENCIAL - NOTA DE CRÉDITO {nc_nome}"
        ws_resumo["A1"].font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
        ws_resumo["A1"].fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        ws_resumo["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws_resumo.row_dimensions[1].height = 35

        ws_resumo["A3"] = "Organização Militar:"; ws_resumo["B3"] = om_nome
        ws_resumo["A4"] = "Seção Responsável:"; ws_resumo["B4"] = secao_nome
        ws_resumo["A5"] = "Nota de Crédito:"; ws_resumo["B5"] = nc_nome
        ws_resumo["A6"] = "Plano Interno (PI):"; ws_resumo["B6"] = dados_nc.get("pi", "Não informado")
        ws_resumo["A7"] = "Natureza Despesa (ND):"; ws_resumo["B7"] = dados_nc.get("nd", "Não informada")
        
        v_rec = float(dados_nc.get("valor_recebido", 0.0))
        v_gasto = sum(float(it.get("Valor Unitário", 0.0)) * int(it.get("Qtd", 0)) for it in itens)
        v_saldo = v_rec - v_gasto
        
        ws_resumo["D3"] = "Valor Total Recebido:"; ws_resumo["E3"] = v_rec; ws_resumo["E3"].number_format = "R$ #,##0.00"
        ws_resumo["D4"] = "Total Comprometido:"; ws_resumo["E4"] = v_gasto; ws_resumo["E4"].number_format = "R$ #,##0.00"
        ws_resumo["D5"] = "Saldo Disponível:"; ws_resumo["E5"] = v_saldo; ws_resumo["E5"].number_format = "R$ #,##0.00"
        
        for row in range(3, 8):
            ws_resumo[f"A{row}"].font = Font(bold=True)
        for row in range(3, 6):
            ws_resumo[f"D{row}"].font = Font(bold=True)

        # ABA 2: ITENS DETALHADOS
        ws_itens = wb.create_sheet(title=limpar_nome_aba("Itens Detalhados"))
        ws_itens.views.sheetView[0].showGridLines = True
        cab_it = ["Item", "Sub Item", "Material", "Qtd", "Valor Unitário", "Valor Total", "Situação", "Fornecedor", "CNPJ", "Pregão", "Ata", "UASG"]
        for c_idx, h in enumerate(cab_it, 1):
            cell = ws_itens.cell(row=1, column=c_idx, value=h)
            cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws_itens.row_dimensions[1].height = 25

        thin = Side(border_style="thin", color="D3D3D3")
        borda = Border(left=thin, right=thin, top=thin, bottom=thin)

        for r_idx, it in enumerate(itens, start=2):
            q = int(it.get("Qtd", 0))
            vu = float(it.get("Valor Unitário", 0.0))
            vt = q * vu
            sub_val = str(it.get("Subitem", "") or "").strip()
            if not sub_val:
                sub_val = determinar_subitem(dados_nc.get("nd", ""), it.get("Nome", ""))
            
            ws_itens.cell(row=r_idx, column=1, value=it.get("Item")).alignment = Alignment(horizontal="center")
            ws_itens.cell(row=r_idx, column=2, value=sub_val).alignment = Alignment(horizontal="center")
            ws_itens.cell(row=r_idx, column=3, value=it.get("Nome"))
            ws_itens.cell(row=r_idx, column=4, value=q).alignment = Alignment(horizontal="center")
            
            c_u = ws_itens.cell(row=r_idx, column=5, value=vu)
            c_u.number_format = "R$ #,##0.00"
            c_u.alignment = Alignment(horizontal="right")
            
            c_t = ws_itens.cell(row=r_idx, column=6, value=vt)
            c_t.number_format = "R$ #,##0.00"
            c_t.alignment = Alignment(horizontal="right")
            
            ws_itens.cell(row=r_idx, column=7, value=it.get("Situação")).alignment = Alignment(horizontal="center")
            ws_itens.cell(row=r_idx, column=8, value=it.get("Fornecedor"))
            ws_itens.cell(row=r_idx, column=9, value=formatar_cnpj(it.get("CNPJ", ""))).alignment = Alignment(horizontal="center")
            ws_itens.cell(row=r_idx, column=10, value=it.get("Pregão")).alignment = Alignment(horizontal="center")
            ws_itens.cell(row=r_idx, column=11, value=it.get("Ata")).alignment = Alignment(horizontal="center")
            ws_itens.cell(row=r_idx, column=12, value=it.get("UASG")).alignment = Alignment(horizontal="center")
            
            for col_idx in range(1, 13):
                ws_itens.cell(row=r_idx, column=col_idx).border = borda

        for ws in [ws_resumo, ws_itens]:
            for col in ws.columns:
                max_len = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[get_column_letter(col[0].column)].width = max(max_len + 3, 12)

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"

    except Exception:
        df_exp = pd.DataFrame(itens)
        csv_str = df_exp.to_csv(index=False, sep=";", decimal=",", encoding="utf-8-sig")
        return csv_str.encode("utf-8-sig"), "text/csv", "csv"

def gerar_planilha_global_ano_completa(ano: str, banco_dados: dict, om_nome: str, secao_nome: str):
    ncs_do_ano = [nc for nc in banco_dados.keys() if nc != "CONFIG_REQUISICAO" and extrair_ano(nc) == ano]
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        ws_resumo = wb.active
        ws_resumo.title = limpar_nome_aba(f"Consolidado {ano}")
        ws_resumo.views.sheetView[0].showGridLines = True
        
        ws_resumo.merge_cells("A1:G1")
        ws_resumo["A1"] = f"EXÉRCITO BRASILEIRO - {om_nome} - GESTÃO ORÇAMENTÁRIA {ano}"
        ws_resumo["A1"].font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
        ws_resumo["A1"].fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        ws_resumo["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws_resumo.row_dimensions[1].height = 35

        ws_it_ano = wb.create_sheet(title=limpar_nome_aba(f"Itens {ano}"))
        ws_it_ano.views.sheetView[0].showGridLines = True
        cab_todos = ["NC de Origem", "PI", "ND", "Item", "Sub Item", "Nomenclatura", "Qtd", "Valor Unitário", "Valor Total", "Situação", "Fornecedor", "CNPJ", "Pregão"]
        for c_i, h in enumerate(cab_todos, 1):
            cell = ws_it_ano.cell(row=1, column=c_i, value=h)
            cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws_it_ano.row_dimensions[1].height = 25

        thin = Side(border_style="thin", color="D3D3D3")
        borda = Border(left=thin, right=thin, top=thin, bottom=thin)

        row_it = 2
        for nc in ncs_do_ano:
            d_nc = banco_dados[nc]
            nd_orig = d_nc.get("nd", "")
            for it in d_nc.get("itens", []):
                q = int(it.get("Qtd", 0))
                vu = float(it.get("Valor Unitário", 0.0))
                vt = q * vu
                sub_val = str(it.get("Subitem", "") or "").strip()
                if not sub_val:
                    sub_val = determinar_subitem(nd_orig, it.get("Nome", ""))
                
                ws_it_ano.cell(row=row_it, column=1, value=nc).alignment = Alignment(horizontal="center")
                ws_it_ano.cell(row=row_it, column=2, value=d_nc.get("pi", "")).alignment = Alignment(horizontal="center")
                ws_it_ano.cell(row=row_it, column=3, value=nd_orig).alignment = Alignment(horizontal="center")
                ws_it_ano.cell(row=row_it, column=4, value=it.get("Item")).alignment = Alignment(horizontal="center")
                ws_it_ano.cell(row=row_it, column=5, value=sub_val).alignment = Alignment(horizontal="center")
                ws_it_ano.cell(row=row_it, column=6, value=it.get("Nome"))
                ws_it_ano.cell(row=row_it, column=7, value=q).alignment = Alignment(horizontal="center")
                
                c_u = ws_it_ano.cell(row=row_it, column=8, value=vu)
                c_u.number_format = "R$ #,##0.00"
                c_u.alignment = Alignment(horizontal="right")
                
                c_t = ws_it_ano.cell(row=row_it, column=9, value=vt)
                c_t.number_format = "R$ #,##0.00"
                c_t.alignment = Alignment(horizontal="right")
                
                ws_it_ano.cell(row=row_it, column=10, value=it.get("Situação")).alignment = Alignment(horizontal="center")
                ws_it_ano.cell(row=row_it, column=11, value=it.get("Fornecedor"))
                ws_it_ano.cell(row=row_it, column=12, value=formatar_cnpj(it.get("CNPJ", ""))).alignment = Alignment(horizontal="center")
                ws_it_ano.cell(row=row_it, column=13, value=it.get("Pregão")).alignment = Alignment(horizontal="center")
                
                for col_idx in range(1, 14):
                    ws_it_ano.cell(row=row_it, column=col_idx).border = borda
                row_it += 1

        for ws in [ws_resumo, ws_it_ano]:
            for col in ws.columns:
                max_len = max(len(str(c.value or "")) for c in col)
                ws.column_dimensions[get_column_letter(col[0].column)].width = max(max_len + 3, 12)

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"

    except Exception:
        todos_itens = []
        for nc in ncs_do_ano:
            for it in banco_dados[nc].get("itens", []):
                it_c = it.copy()
                it_c["NC_Origem"] = nc
                todos_itens.append(it_c)
        df_exp = pd.DataFrame(todos_itens)
        csv_str = df_exp.to_csv(index=False, sep=";", decimal=",", encoding="utf-8-sig")
        return csv_str.encode("utf-8-sig"), "text/csv", "csv"

# =====================================================================
# 6. TELA DE LOGIN E CADASTRO INICIAL
# =====================================================================
if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None

if st.session_state.usuario_logado is None:
    st.markdown("""
    <div style="text-align: center; margin-top: 15px; margin-bottom: 30px;">
        <div style="display: inline-flex; align-items: center; justify-content: center; width: 64px; height: 64px; border-radius: 16px; background: linear-gradient(135deg, #15803d 0%, #166534 100%); box-shadow: 0 4px 14px rgba(34, 197, 94, 0.3); font-size: 32px; margin-bottom: 12px;">🇧🇷</div>
        <div style="font-size: 11px; font-weight: 800; letter-spacing: 2px; color: #4ade80; text-transform: uppercase;">Exército Brasileiro • Comando Militar</div>
        <h1 style="font-size: 28px; font-weight: 800; color: #f8fafc; margin-top: 6px; margin-bottom: 6px; letter-spacing: -0.5px;">Sistema Integrado de Gestão Orçamentária & Pregões</h1>
        <p style="color: #94a3b8; font-size: 15px; margin: 0; max-width: 600px; margin-left: auto; margin-right: auto;">Controle de Recursos, Notas de Crédito, Aquisições e Atas de Registro de Preços</p>
    </div>
    """, unsafe_allow_html=True)
    
    col_login, col_divisor, col_cadastro = st.columns([4.2, 0.6, 4.2])
    
    with col_login:
        st.markdown("""
        <div style="margin-bottom: 12px;">
            <h3 style="font-size: 18px; font-weight: 700; color: #f8fafc; margin: 0;">🔑 Acesso ao Sistema</h3>
            <p style="font-size: 13px; color: #94a3b8; margin: 2px 0 0 0;">Informe suas credenciais autorizadas para ingressar</p>
        </div>
        """, unsafe_allow_html=True)
        with st.form("form_login"):
            usuario_login = st.text_input("Usuário de Acesso:").strip().lower()
            senha_login = st.text_input("Senha:", type="password")
            btn_login = st.form_submit_button("Entrar no Sistema", type="primary", use_container_width=True)
            
            if btn_login:
                if not usuario_login or not senha_login:
                    st.warning("Preencha usuário e senha.")
                elif supabase is None:
                    st.error("⚠️ Banco de dados indisponível no momento. Tente novamente em instantes.")
                else:
                    try:
                        resposta = supabase.table("usuarios").select("*").eq("id", usuario_login).execute()
                        if resposta.data and len(resposta.data) > 0:
                            usuario_db = resposta.data[0]
                            if checar_senha(senha_login, usuario_db.get("senha", "")):
                                if usuario_db.get("senha") == senha_login:
                                    try:
                                        supabase.table("usuarios").update({"senha": hash_senha(senha_login)}).eq("id", usuario_login).execute()
                                    except Exception:
                                        pass
                                
                                st.session_state.usuario_logado = usuario_login
                                st.rerun()
                            else:
                                st.error("Senha incorreta!")
                        else:
                            st.error("Usuário não encontrado!")
                    except Exception as err:
                        st.error(formatar_erro_supabase(err, "autenticação de usuário"))
                
    with col_divisor:
        st.write("")

    with col_cadastro:
        st.markdown("""
        <div style="margin-bottom: 12px;">
            <h3 style="font-size: 18px; font-weight: 700; color: #f8fafc; margin: 0;">🛡️ Cadastrar Conta Matriz da OM</h3>
            <p style="font-size: 13px; color: #94a3b8; margin: 2px 0 0 0;">Apenas para o Fiscal Administrativo da Organização Militar</p>
        </div>
        """, unsafe_allow_html=True)
        st.info("⚠️ **Acesso Restrito:** Apenas o **Fiscal Administrativo** pode criar a primeira conta da OM. Contas de **Chefe** e **Operador** devem ser criadas pelo Fiscal internamente.")
        with st.form("form_cadastro"):
            novo_user = st.text_input("Escolha um nome de Usuário:").strip().lower()
            nova_senha = st.text_input("Crie uma Senha:", type="password")
            novo_nome = st.text_input("Seu Nome/Posto (Ex: Cap Silva):")
            nova_om = st.text_input("Sua OM (Ex: 1º Btl):").strip().upper()
            
            col_cad1, col_cad2 = st.columns(2)
            with col_cad1:
                nova_secao = st.text_input("Sua Seção Primária (Ex: FISCALIZACAO):").strip().upper()
            with col_cad2:
                novo_perfil = st.selectbox("Nível de Acesso Inicial:", ["Fiscal"])
            
            btn_cadastrar = st.form_submit_button("Criar Conta Matriz (Fiscal)", type="secondary", use_container_width=True)
            
            if btn_cadastrar:
                if not novo_user or not nova_senha or not novo_nome or not nova_om or not nova_secao:
                    st.warning("Preencha todos os campos obrigatórios.")
                elif supabase is None:
                    st.error("⚠️ Banco de dados indisponível no momento. Tente novamente em instantes.")
                else:
                    try:
                        verifica_user = supabase.table("usuarios").select("id").eq("id", novo_user).execute()
                        if verifica_user.data and len(verifica_user.data) > 0:
                            st.error("Este nome de usuário já está em uso.")
                        else:
                            verifica_fiscal = supabase.table("usuarios").select("id").eq("om", nova_om).eq("perfil", "Fiscal").execute()
                            
                            if verifica_fiscal.data and len(verifica_fiscal.data) > 0:
                                st.error("⛔ Esta OM já possui um Fiscal cadastrado no sistema. Solicite a ele a criação da sua conta.")
                            else:
                                supabase.table("usuarios").insert({
                                    "id": novo_user, 
                                    "senha": hash_senha(nova_senha), 
                                    "nome": novo_nome, 
                                    "om": nova_om, 
                                    "secao": nova_secao, 
                                    "perfil": novo_perfil
                                }).execute()
                                
                                id_secao = f"{nova_om}_{nova_secao}"
                                verifica_banco = supabase.table("dados").select("id").eq("id", id_secao).execute()
                                if not verifica_banco.data or len(verifica_banco.data) == 0:
                                    supabase.table("dados").insert({"id": id_secao, "ncs": {}}).execute()
                                    
                                st.success("✅ Conta de Fiscal criada com sucesso! Faça o login ao lado.")
                    except Exception as err:
                        st.error(formatar_erro_supabase(err, "cadastro de militar"))

    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: #94a3b8; font-size: 13px; padding-top: 15px; padding-bottom: 25px;'>"
        "Criado e Desenvolvido por:<br><b style='color: #f1f5f9; font-size: 15px;'>2º Sgt Com Thales Winkler</b><br><br>"
        "<i>Sistema em constante evolução. Sugestões e suporte:<br>"
        "<a href='mailto:winkler.thales@eb.mil.br' style='color: #4ade80; text-decoration: none; font-weight: 600;'>winkler.thales@eb.mil.br</a></i>"
        "</div>", 
        unsafe_allow_html=True
    )
    st.stop() 

# =====================================================================
# 7. CARREGAMENTO DOS DADOS DO MILITAR LOGADO
# =====================================================================
usuario_atual = st.session_state.usuario_logado

if not supabase:
    st.error("Serviço de banco de dados não inicializado. Verifique a URL do Supabase.")
    if st.button("Voltar ao Login"):
        st.session_state.usuario_logado = None
        st.rerun()
    st.stop()

if "perfil_usuario" not in st.session_state or st.session_state.get("perfil_usuario_id") != usuario_atual:
    try:
        resp_perfil = supabase.table("usuarios").select("*").eq("id", usuario_atual).execute()
    except Exception as e:
        st.error(formatar_erro_supabase(e, "carregamento dos dados do usuário"))
        if st.button("🔄 Tentar novamente"):
            st.rerun()
        if st.button("🚪 Sair"):
            st.session_state.usuario_logado = None
            st.session_state.pop("perfil_usuario", None)
            st.rerun()
        st.stop()

    if not resp_perfil or not resp_perfil.data:
        st.session_state.usuario_logado = None
        st.session_state.pop("perfil_usuario", None)
        st.rerun()
        st.stop()
        perfil = {}
    else:
        st.session_state.perfil_usuario = resp_perfil.data[0]
        st.session_state.perfil_usuario_id = usuario_atual

perfil = st.session_state.get("perfil_usuario", {})
om_user = perfil.get("om", "Não informada")
secao_user = perfil.get("secao", "Geral")
tipo_perfil = perfil.get("perfil", "Operador")

# =====================================================================
# 8. BARRA LATERAL (SIDEBAR)
# =====================================================================
st.sidebar.title("💰 Gestão Orçamentária")
st.sidebar.markdown("---")
st.sidebar.markdown("### 🛠 Estação de Trabalho")
st.sidebar.info(f"**Militar:** {perfil.get('nome')}\n\n**OM:** {om_user}\n\n**Seção Primária:** {secao_user}")

if tipo_perfil == "Fiscal":
    st.sidebar.warning("🛡️ **Perfil: FISCAL (Somente Leitura / Auditoria Global)**")
elif tipo_perfil == "Chefe":
    st.sidebar.success(f"👑 **Perfil: CHEFE**\n\n**Seção:** {secao_user}")
else:
    st.sidebar.info(f"👤 **Perfil: OPERADOR**\n\n**Seção:** {secao_user}")

with st.sidebar.expander("⚙️ Alterar Minha Senha"):
    with st.form("form_alterar_senha"):
        nova_senha_input = st.text_input("Nova Senha:", type="password")
        confirma_senha_input = st.text_input("Confirmar Nova Senha:", type="password")
        btn_salvar_senha = st.form_submit_button("Atualizar Senha", type="primary", use_container_width=True)
        
        if btn_salvar_senha:
            if not nova_senha_input or not confirma_senha_input:
                st.error("Preencha ambos os campos.")
            elif nova_senha_input != confirma_senha_input:
                st.error("As senhas não coincidem.")
            else:
                try:
                    supabase.table("usuarios").update({"senha": hash_senha(nova_senha_input)}).eq("id", usuario_atual).execute()
                    st.success("✅ Senha atualizada com sucesso!")
                except Exception as e:
                    st.error(formatar_erro_supabase(e, "atualização de senha"))

st.sidebar.markdown("---")
if st.sidebar.button("Sair da Conta (Logout)", use_container_width=True):
    st.session_state.usuario_logado = None
    st.session_state.pop("perfil_usuario", None)
    st.session_state.pop("secoes_da_om", None)
    if "banco" in st.session_state: del st.session_state.banco
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.markdown(
    "<div style='text-align: center; color: gray; font-size: 12px;'>"
    "Criado e Desenvolvido por:<br><b>2º Sgt Com Thales Winkler</b><br><br>"
    "<i>Sistema em constante evolução. Sugestões e suporte:<br>"
    "<a href='mailto:winkler.thales@eb.mil.br'>winkler.thales@eb.mil.br</a></i>"
    "</div>", 
    unsafe_allow_html=True
)

# =====================================================================
# 9. FILTROS SUPERIORES NO TOPO DA PÁGINA (MAIS ESPAÇO ÚTIL)
# =====================================================================
OPCAO_TODAS_SECOES = "🌟 TODAS AS SEÇÕES DA OM"

# Recupera as seções cadastradas da OM com tolerância a falhas e cache de sessão
if "secoes_da_om" not in st.session_state or st.session_state.get("secoes_da_om_om") != om_user:
    secoes_da_om = []
    try:
        if supabase:
            resp_secoes = supabase.table("usuarios").select("secao").eq("om", om_user).execute()
            if resp_secoes and resp_secoes.data:
                secoes_da_om = sorted(list(set([r["secao"] for r in resp_secoes.data if r.get("secao")])))
    except Exception:
        pass

    if not secoes_da_om:
        secoes_da_om = [secao_user]
    st.session_state.secoes_da_om = secoes_da_om
    st.session_state.secoes_da_om_om = om_user
else:
    secoes_da_om = st.session_state.secoes_da_om

# Linha de filtros no topo acima do conteúdo
col_topo_ano, col_topo_sec = st.columns([1.5, 3.5])

with col_topo_sec:
    if tipo_perfil == "Fiscal":
        opcoes_secao = [OPCAO_TODAS_SECOES] + secoes_da_om
        idx_sec_ini = 0
        if "filtro_secao_topo" in st.session_state and st.session_state["filtro_secao_topo"] in opcoes_secao:
            idx_sec_ini = opcoes_secao.index(st.session_state["filtro_secao_topo"])
        secao_ativa = st.selectbox(
            "🏢 Seção da OM para Análise / Operação:",
            opcoes_secao,
            index=idx_sec_ini,
            key="filtro_secao_topo",
            help="Como Fiscal, selecione uma seção específica ou visualize toda a OM unificada."
        )
    else:
        secao_ativa = secao_user
        st.text_input("🏢 Seção Ativa:", value=f"{secao_user} (Sua Seção)", disabled=True)

# Definição e carregamento do cofre de dados conforme Seção Ativa
if tipo_perfil == "Fiscal" and secao_ativa == OPCAO_TODAS_SECOES:
    id_banco = f"{om_user}_TODAS"
    def carregar_dados_banco():
        try:
            if not supabase: return {}
            resp = supabase.table("dados").select("*").like("id", f"{om_user}_%").execute()
            banco_unificado = {}
            for linha in (resp.data or []):
                ncs_sec = linha.get("ncs", {})
                if isinstance(ncs_sec, dict):
                    for nc, val in ncs_sec.items():
                        if nc != "CONFIG_REQUISICAO":
                            banco_unificado[nc] = val
                        else:
                            if "CONFIG_REQUISICAO" not in banco_unificado:
                                banco_unificado["CONFIG_REQUISICAO"] = val
            return banco_unificado
        except Exception as e:
            st.error(formatar_erro_supabase(e, "carregamento das notas de crédito da OM"))
            return {}
else:
    id_banco = f"{om_user}_{secao_ativa}"
    def carregar_dados_banco():
        try:
            if not supabase: return {}
            resp_dados = supabase.table("dados").select("ncs").eq("id", id_banco).execute()
            if resp_dados and resp_dados.data and len(resp_dados.data) > 0:
                return resp_dados.data[0].get("ncs", {})
        except Exception as e:
            st.error(formatar_erro_supabase(e, "carregamento dos dados da seção"))
        return {}

if "banco" not in st.session_state or st.session_state.get("secao_carregada") != id_banco:
    st.session_state.banco = carregar_dados_banco()
    st.session_state.secao_carregada = id_banco

banco_dados = st.session_state.banco

def salvar_dados(dados_para_salvar):
    if tipo_perfil == "Fiscal" and secao_ativa == OPCAO_TODAS_SECOES:
        return
    try:
        if supabase:
            supabase.table("dados").update({"ncs": dados_para_salvar}).eq("id", id_banco).execute()
    except Exception as e:
        st.error(formatar_erro_supabase(e, "salvamento de dados no banco"))

# Abertura inicial garantida no ano calendário corrente (vira automaticamente para 2027 na virada do ano)
ano_atual_sistema = _ano_calendario_atual()
anos_disponiveis = set(extrair_ano(nc) for nc in banco_dados.keys() if nc != "CONFIG_REQUISICAO" and extrair_ano(nc))
anos_disponiveis.add(ano_atual_sistema)
lista_anos = sorted(list(anos_disponiveis), reverse=True)
idx_ano_padrao = lista_anos.index(ano_atual_sistema) if ano_atual_sistema in lista_anos else 0

if st.session_state.get("ano_calendario_ref") != ano_atual_sistema:
    st.session_state["ano_calendario_ref"] = ano_atual_sistema
    st.session_state["filtro_ano_topo"] = ano_atual_sistema

with col_topo_ano:
    idx_ano_sel = idx_ano_padrao
    if "filtro_ano_topo" in st.session_state and st.session_state["filtro_ano_topo"] in lista_anos:
        idx_ano_sel = lista_anos.index(st.session_state["filtro_ano_topo"])
    ano_selecionado = st.selectbox("📅 Exercício (Ano):", lista_anos, index=idx_ano_sel, key="filtro_ano_topo")

ncs_do_ano = [nc for nc in banco_dados.keys() if nc != "CONFIG_REQUISICAO" and extrair_ano(nc) == ano_selecionado]

# Título Principal e Banner
st.markdown(f"""
<div style="background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); padding: 16px 22px; border-radius: 12px; color: white; display: flex; align-items: center; justify-content: space-between; margin-top: 10px; margin-bottom: 20px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1); flex-wrap: wrap; gap: 12px;">
  <div style="display: flex; align-items: center; gap: 14px;">
    <div style="font-size: 28px;">🇧🇷</div>
    <div>
      <div style="font-size: 11px; font-weight: 700; letter-spacing: 1.5px; color: #94a3b8; text-transform: uppercase;">Exército Brasileiro • Gestão Orçamentária</div>
      <div style="font-size: 20px; font-weight: 800; color: #f8fafc; letter-spacing: -0.3px;">Controle de Recursos, NCs & Pregões</div>
    </div>
  </div>
  <div style="display: flex; gap: 8px; align-items: center; flex-wrap: wrap;">
    <span style="background: rgba(180, 83, 9, 0.5); color: #fef3c7; padding: 6px 12px; border-radius: 8px; font-size: 12px; font-weight: 700; border: 1px solid rgba(245, 158, 11, 0.3);">ANO: {ano_selecionado}</span>
    <span style="background: rgba(30, 58, 138, 0.5); color: #bfdbfe; padding: 6px 12px; border-radius: 8px; font-size: 12px; font-weight: 700; border: 1px solid rgba(59, 130, 246, 0.3);">OM: {om_user}</span>
    <span style="background: rgba(20, 83, 45, 0.5); color: #bbf7d0; padding: 6px 12px; border-radius: 8px; font-size: 12px; font-weight: 700; border: 1px solid rgba(34, 197, 94, 0.3);">SEÇÃO: {secao_ativa}</span>
    <span style="background: rgba(51, 65, 85, 0.8); color: #e2e8f0; padding: 6px 12px; border-radius: 8px; font-size: 12px; font-weight: 700; border: 1px solid rgba(148, 163, 184, 0.2);">{tipo_perfil.upper()}</span>
  </div>
</div>
""", unsafe_allow_html=True)

tab_cadastro, tab_visualizacao, tab_visao_global, tab_consulta_pregoes, tab_acessos = st.tabs([
    "📝 Cadastrar e Lançar Compras",
    "📊 Controle Individual por NC",
    "📈 Visão Global do Ano",
    "🔎 Consultar Pregões & Importar para NC",
    "👥 Gerenciar Acessos"
])

# =====================================================================
# =====================================================================
# ABA 1: CADASTRO MANUAL
# =====================================================================
with tab_cadastro:
    if tipo_perfil == "Fiscal":
        st.error("🛡️ **Acesso Negado:** O perfil de Fiscal possui acesso de Auditoria e Visualização.")
    else:
        st.subheader("1. Cadastrar Nova Nota de Crédito (NC)")
        
        lista_nds = list(set([dados.get("nd", "") for nc, dados in banco_dados.items() if nc != "CONFIG_REQUISICAO" and isinstance(dados, dict) and dados.get("nd", "").strip()]))
        lista_pis = list(set([dados.get("pi", "") for nc, dados in banco_dados.items() if nc != "CONFIG_REQUISICAO" and isinstance(dados, dict) and dados.get("pi", "").strip()]))
        
        opcoes_nd = ["➕ Digitar Nova ND..."] + sorted(lista_nds)
        opcoes_pi = ["➕ Digitar Novo PI..."] + sorted(lista_pis)
        
        col_nc1, col_nc2, col_nc3 = st.columns(3)
        with col_nc1:
            nova_nc = st.text_input(f"Número da NC (Ex: {ano_atual_sistema}NC000511):", "", key="cad_numero_nc").strip().upper()
            valor_nc = st.number_input("Valor Total Recebido na NC (R$):", min_value=0.0, step=100.0, key="cad_valor_nc")
        
        with col_nc2:
            pi_selecionado = st.selectbox("Plano Interno (PI):", opcoes_pi)
            if pi_selecionado == "➕ Digitar Novo PI...":
                novo_pi = st.text_input("Digite o PI:").strip().upper()
            else:
                novo_pi = pi_selecionado
                
        with col_nc3:
            nd_selecionada = st.selectbox("Natureza de Despesa (ND):", opcoes_nd)
            if nd_selecionada == "➕ Digitar Nova ND...":
                nova_nd = st.text_input("Digite a ND:").strip()
            else:
                nova_nd = nd_selecionada
        
        if st.button("💾 Registrar Nova Nota de Crédito", type="primary", key="btn_cad_nc"):
            if nova_nc:
                if nova_nc != "CONFIG_REQUISICAO" and nova_nc not in banco_dados:
                    banco_dados[nova_nc] = {"valor_recebido": valor_nc, "nd": nova_nd, "pi": novo_pi, "itens": []}
                    salvar_dados(banco_dados)
                    st.session_state.banco = banco_dados
                    st.success(f"NC {nova_nc} salva com sucesso na seção {secao_ativa}!")
                    st.rerun()
                else:
                    st.warning("Esta NC já existe ou o nome é inválido.")
            else:
                st.warning("Por favor, digite o número da NC.")
        
        if ncs_do_ano:
            st.markdown("---")
            st.subheader("✏ Alterar Dados de uma NC Existente")
            
            nc_para_editar = st.selectbox(f"Selecione a NC ({ano_selecionado}) para alterar:", ncs_do_ano, key="editar_select_nc")
            
            dados_atuais = banco_dados[nc_para_editar]
            valor_atual = dados_atuais.get("valor_recebido", 0.0)
            nd_atual = dados_atuais.get("nd", "")
            pi_atual = dados_atuais.get("pi", "")
            
            col_ed1, col_ed2, col_ed3, col_ed4 = st.columns(4)
            with col_ed1:
                nome_editado = st.text_input("Número da NC:", value=nc_para_editar, key=f"edit_numero_nc_{nc_para_editar}").strip().upper()
            with col_ed2:
                pi_editado = st.text_input("Plano Interno (PI):", value=pi_atual, key=f"edit_pi_nc_{nc_para_editar}").strip().upper()
            with col_ed3:
                nd_editada = st.text_input("Natureza de Despesa (ND):", value=nd_atual, key=f"edit_nd_nc_{nc_para_editar}").strip()
            with col_ed4:
                valor_editado = st.number_input("Valor Total (R$):", value=float(valor_atual), min_value=0.0, step=100.0, key=f"edit_valor_nc_{nc_para_editar}")
            
            if st.button("🔄 Confirmar Alterações da NC", type="secondary", key="btn_edit_nc"):
                if nome_editado:
                    if nome_editado != nc_para_editar and nome_editado in banco_dados:
                        st.error("Erro: Já existe outra NC cadastrada com esse novo número.")
                    else:
                        dados_preservados = banco_dados.pop(nc_para_editar)
                        dados_preservados["valor_recebido"] = valor_editado
                        dados_preservados["nd"] = nd_editada
                        dados_preservados["pi"] = pi_editado
                        banco_dados[nome_editado] = dados_preservados
                        salvar_dados(banco_dados)
                        st.session_state.banco = banco_dados
                        st.success(f"Dados da NC '{nome_editado}' atualizados com sucesso!")
                        st.rerun()
                else:
                    st.warning("O número da NC não pode ficar em branco.")

            st.markdown("---")
            st.subheader("🚨 Deletar Nota de Crédito Inteira")
            nc_para_deletar_toda = st.selectbox(f"Selecione a NC ({ano_selecionado}) para APAGAR:", ncs_do_ano, key="nc_del_toda")
            if st.button("💥 DELETAR NC E TODOS OS ITENS", type="primary", key="btn_del_nc"):
                banco_dados.pop(nc_para_deletar_toda)
                salvar_dados(banco_dados)
                st.session_state.banco = banco_dados
                st.success(f"NC {nc_para_deletar_toda} excluída com sucesso!")
                st.rerun()

        st.markdown("---")
        st.subheader("2. Lançar Itens Manualmente")
        
        if ncs_do_ano:
            nc_selecionada_cad = st.selectbox("Selecione a NC para vincular este item:", ncs_do_ano, key="cad_item_select_nc")
            
            col_it1, col_it2, col_it3 = st.columns(3)
            with col_it1:
                nr_item = st.number_input("Nº do Item:", min_value=1, step=1, key="item_nr")
                nome_resumido = st.text_input("Nome do Material:", "", key="item_nome").strip()
                nd_nc_selecionada = banco_dados[nc_selecionada_cad].get("nd", "")
                opcoes_sub_cad, idx_sub_cad, mapa_sub_cad = montar_opcoes_subitem(nd_nc_selecionada, nome_resumido)
                sub_sel_cad = st.selectbox(
                    "Sub Item (Correspondências na Função da ND):",
                    opcoes_sub_cad,
                    index=idx_sub_cad,
                    help=f"Pesquisa realizada na FUNÇÃO oficial do SIAFI da ND {nd_nc_selecionada}. Selecione entre as correspondências identificadas ou escolha outro subitem.",
                    key="cad_item_subitem_select"
                )
                if sub_sel_cad == "✏️ Digitar outro código manualmente...":
                    subitem_digitado = st.text_input("Digite o Subitem (2 dígitos):", max_chars=2, key="item_subitem_manual").strip()
                else:
                    subitem_digitado = mapa_sub_cad.get(sub_sel_cad, extrair_codigo_subitem(sub_sel_cad))
                
                funcao_cad_txt = obter_funcao_subitem(nd_nc_selecionada, subitem_digitado)
                if funcao_cad_txt:
                    st.caption(f"📖 **Função do Subitem {subitem_digitado}:** {funcao_cad_txt}")
                valor_unitario = st.number_input("Valor Unitário (R$):", min_value=0.0, step=0.01, key="item_valor")
                quantidade = st.number_input("Quantidade:", min_value=0, step=1, key="item_qtd")
            with col_it2:
                nr_uasg = st.text_input("Nº da UASG:", "160001", key="item_uasg").strip()
                nr_pregao = st.text_input("Nº do Pregão / Processo:", "", key="item_pregao").strip()
                nr_ata = st.text_input("Nº da Ata:", "", key="item_ata").strip()
            with col_it3:
                fornecedor = st.text_input("Nome do Fornecedor / Empresa:", "", key="item_forn").strip().upper()
                cnpj = st.text_input("CNPJ do Fornecedor:", "", key="item_cnpj").strip()
                
                opcoes_sit = ["Planejamento", "Aguardando entrega", "Recebido", "➕ Outra (Digitar)..."]
                sit_selecionada = st.selectbox("Situação Atual do Recurso:", opcoes_sit, key="item_sit")
                if sit_selecionada == "➕ Outra (Digitar)...":
                    situacao = st.text_input("Digite a Situação:").strip()
                else:
                    situacao = sit_selecionada
            
            if st.button("➕ Adicionar Item ao Planejamento", type="primary", key="btn_add_item"):
                if nome_resumido:
                    cnpj_formatado = formatar_cnpj(cnpj)
                    sub_final = subitem_digitado if subitem_digitado else determinar_subitem(nd_nc_selecionada, nome_resumido)
                    novo_item = {
                        "Item": int(nr_item), "Subitem": sub_final, "Nome": nome_resumido, "Valor Unitário": float(valor_unitario),
                        "Qtd": int(quantidade), "Total": float(valor_unitario * quantidade), "UASG": nr_uasg,
                        "Pregão": nr_pregao, "Ata": nr_ata, "Fornecedor": fornecedor if fornecedor else "NÃO INFORMADO",
                        "CNPJ": cnpj_formatado, "Situação": situacao
                    }
                    banco_dados[nc_selecionada_cad]["itens"].append(novo_item)
                    salvar_dados(banco_dados)
                    st.session_state.banco = banco_dados
                    st.success("Item adicionado com sucesso!")
                    st.rerun()
                else:
                    st.error("Preencha o Nome do Material.")
        else:
            st.info("Cadastre uma Nota de Crédito (NC) para este ano primeiro.")

# =====================================================================
# ABA 2: VISUALIZAÇÃO E CONTROLE POR NC
# =====================================================================
with tab_visualizacao:
    if ncs_do_ano:
        with st.expander("🔍 Pesquisa Rápida de Materiais no Ano (Localizar Item e NC)", expanded=False):
            termo_busca = st.text_input("Digite o nome do material, fornecedor, pregão ou CNPJ:").strip().lower()
            if termo_busca:
                resultados_busca = []
                for nc_chave in ncs_do_ano:
                    itens_nc = banco_dados[nc_chave].get("itens", [])
                    pi_nc = banco_dados[nc_chave].get("pi", "S/PI")
                    nd_nc = banco_dados[nc_chave].get("nd", "S/ND")
                    for it in itens_nc:
                        texto_completo = f"{it.get('Nome', '')} {it.get('Fornecedor', '')} {it.get('Pregão', '')} {it.get('CNPJ', '')}".lower()
                        if termo_busca in texto_completo:
                            qtd_item = int(it.get("Qtd", 0))
                            v_unit_item = float(it.get("Valor Unitário", 0.0))
                            sub_it = it.get("Subitem", "") or determinar_subitem(nd_nc, it.get("Nome", ""))
                            resultados_busca.append({
                                "NC Vinculada": nc_chave,
                                "PI / ND": f"{pi_nc} / {nd_nc}",
                                "Item": it.get("Item"),
                                "Sub Item": sub_it,
                                "Material": it.get("Nome"),
                                "Qtd": qtd_item,
                                "Valor Unitário": f"R$ {v_unit_item:,.2f}",
                                "Valor Total": f"R$ {(qtd_item * v_unit_item):,.2f}",
                                "Fornecedor": it.get("Fornecedor"),
                                "Pregão": it.get("Pregão", "N/I"),
                                "Situação": it.get("Situação")
                            })
                if resultados_busca:
                    st.success(f"🎯 Encontrado(s) **{len(resultados_busca)}** registro(s). A coluna **NC Vinculada** indica a qual NC o item pertence:")
                    st.dataframe(pd.DataFrame(resultados_busca), use_container_width=True, hide_index=True)
                    
                    st.markdown("##### 🚀 Acesso Direto à Nota de Crédito:")
                    for idx_b, res_it in enumerate(resultados_busca[:20]):
                        c_info, c_btn = st.columns([3.5, 1.5])
                        with c_info:
                            st.markdown(f"**Item {res_it['Item']}:** {res_it['Material']} — *Fornecedor:* {res_it['Fornecedor']} — *Status:* `{res_it['Situação']}`")
                        with c_btn:
                            nc_alvo = res_it['NC Vinculada']
                            if st.button(f"👉 Ir para NC {nc_alvo}", key=f"btn_ir_nc_res_{idx_b}_{nc_alvo}", use_container_width=True):
                                st.session_state["vis_item_select_nc"] = nc_alvo
                                st.session_state["filtro_pi_tab2"] = "TODOS OS PIs"
                                st.rerun()
                else:
                    st.warning("Nenhum material encontrado com os termos digitados.")

        pis_disponiveis = list(set([banco_dados[nc].get("pi", "Não informado") for nc in ncs_do_ano if isinstance(banco_dados[nc], dict) and banco_dados[nc].get("pi", "Não informado").strip()]))
        opcoes_filtro_pi = ["TODOS OS PIs"] + sorted(pis_disponiveis)
        
        col_filtro1, col_filtro_sit, col_filtro2 = st.columns([1.5, 1.8, 2.0])
        with col_filtro1:
            filtro_pi = st.selectbox("📌 Filtrar por PI:", opcoes_filtro_pi, key="filtro_pi_tab2")
        
        with col_filtro_sit:
            filtro_situacao_tab2 = st.multiselect(
                "🚦 Filtrar Itens por Situação:",
                ["Planejamento", "Aguardando entrega", "Recebido"],
                default=["Planejamento", "Aguardando entrega", "Recebido"],
                help="Desmarque 'Recebido' para ocultar itens já recebidos ou fornecedores já finalizados.",
                key="filtro_sit_tab2"
            )
        
        if not filtro_situacao_tab2:
            ncs_filtradas = []
            msg_aviso_filtro = "⚠️ Nenhuma Situação selecionada no filtro acima. Selecione ao menos uma opção (ex: 'Planejamento', 'Aguardando entrega' ou 'Recebido') para visualizar as NCs."
        else:
            ncs_candidatas = ncs_do_ano if filtro_pi == "TODOS OS PIs" else [nc for nc in ncs_do_ano if banco_dados[nc].get("pi", "Não informado") == filtro_pi]
            ncs_filtradas = []
            for nc in ncs_candidatas:
                itens_nc = banco_dados[nc].get("itens", [])
                if not itens_nc:
                    if "Planejamento" in filtro_situacao_tab2:
                        ncs_filtradas.append(nc)
                else:
                    tem_item = any(
                        (str(it.get("Situação", "Planejamento") or "Planejamento").strip() in filtro_situacao_tab2)
                        for it in itens_nc
                    )
                    if tem_item:
                        ncs_filtradas.append(nc)
            msg_aviso_filtro = "Nenhuma NC encontrada para os filtros selecionados (PI e Situação)."
            
        with col_filtro2:
            if ncs_filtradas:
                if "vis_item_select_nc" in st.session_state and st.session_state["vis_item_select_nc"] not in ncs_filtradas:
                    del st.session_state["vis_item_select_nc"]
                nc_selecionada_vis = st.selectbox("Selecione a NC para Gerenciamento e Análise:", ncs_filtradas, key="vis_item_select_nc")
            else:
                nc_selecionada_vis = None
                if "vis_item_select_nc" in st.session_state:
                    del st.session_state["vis_item_select_nc"]
                st.selectbox("Selecione a NC para Gerenciamento e Análise:", ["Nenhuma NC com estes filtros"], disabled=True, key="vis_item_select_nc_disabled")
            
        if not nc_selecionada_vis:
            st.warning(msg_aviso_filtro)
        else:
            dados_nc = banco_dados.get(nc_selecionada_vis, {})
            total_recebido = dados_nc.get("valor_recebido", 0.0)
            nd_vinculada = dados_nc.get("nd", "Não informada")
            pi_vinculado = dados_nc.get("pi", "Não informado")
            
            st.markdown(f"**PI:** `{pi_vinculado}` &nbsp;&nbsp;|&nbsp;&nbsp; **ND:** `{nd_vinculada}`")
            
            itens_nc_lista = dados_nc.get("itens", [])
            if itens_nc_lista:
                precisa_salvar_subitens = False
                for idx_i, it in enumerate(itens_nc_lista):
                    if not it.get("_uid"):
                        it["_uid"] = f"it_{nc_selecionada_vis}_{idx_i}_{uuid.uuid4().hex[:6]}"
                        precisa_salvar_subitens = True
                    try:
                        v_u = float(pd.to_numeric(it.get("Valor Unitário", 0.0), errors="coerce") or 0.0)
                    except Exception:
                        v_u = 0.0
                    try:
                        q_u = int(pd.to_numeric(it.get("Qtd", 0), errors="coerce") or 0)
                    except Exception:
                        q_u = 0
                    it["Total"] = v_u * q_u
                    it["CNPJ"] = formatar_cnpj(it.get("CNPJ", ""))
                    if not str(it.get("Subitem", "") or "").strip():
                        it["Subitem"] = determinar_subitem(nd_vinculada, it.get("Nome", ""))
                        precisa_salvar_subitens = True
                
                if precisa_salvar_subitens and tipo_perfil != "Fiscal":
                    salvar_dados(banco_dados)
                    st.session_state.banco = banco_dados
                
                df_base_mestre = pd.DataFrame(itens_nc_lista)
            else:
                df_base_mestre = pd.DataFrame(columns=[
                    "Item", "Subitem", "Nome", "Qtd", "Valor Unitário", "Total", 
                    "Situação", "Fornecedor", "CNPJ", "Pregão", "Ata", "UASG"
                ])
                
            if not df_base_mestre.empty:
                if "Situação" not in df_base_mestre.columns:
                    df_base_mestre["Situação"] = "Planejamento"
                else:
                    df_base_mestre["Situação"] = df_base_mestre["Situação"].fillna("Planejamento").astype(str).str.strip()
                    df_base_mestre["Situação"] = df_base_mestre["Situação"].apply(
                        lambda s: s if s in ["Planejamento", "Aguardando entrega", "Recebido"] else "Planejamento"
                    )
                if "Subitem" not in df_base_mestre.columns:
                    df_base_mestre["Subitem"] = [determinar_subitem(nd_vinculada, n) for n in df_base_mestre["Nome"]]
                else:
                    df_base_mestre["Subitem"] = df_base_mestre.apply(
                        lambda r: str(r["Subitem"]).strip() if str(r.get("Subitem", "") or "").strip() else determinar_subitem(nd_vinculada, r.get("Nome", "")),
                        axis=1
                    )
                df_base_mestre["Valor Unitário"] = pd.to_numeric(df_base_mestre["Valor Unitário"], errors="coerce").fillna(0.0)
                df_base_mestre["Qtd"] = pd.to_numeric(df_base_mestre["Qtd"], errors="coerce").fillna(0).astype(int)
                df_base_mestre["Total"] = df_base_mestre["Valor Unitário"] * df_base_mestre["Qtd"]
                total_gasto_geral = df_base_mestre["Total"].sum()
            else:
                total_gasto_geral = 0.0
            
            saldo_disponivel = total_recebido - total_gasto_geral
            
            st.write("")
            card1, card2, card3 = st.columns(3)
            with card1:
                st.metric("Total Recebido na NC", f"R$ {total_recebido:,.2f}")
            with card2:
                st.metric("Total Planejado / Gasto", f"R$ {total_gasto_geral:,.2f}", delta=f"R$ {total_gasto_geral:,.2f}", delta_color="inverse")
            with card3:
                st.metric("Saldo Restante Disponível", f"R$ {saldo_disponivel:,.2f}")

            if not df_base_mestre.empty:
                st.markdown("---")
                st.markdown("### 📈 Resumo Gráfico das Aquisições")
                col_graf1, col_graf2 = st.columns(2)
                
                with col_graf1:
                    st.markdown("**Valores Comprometidos por Fornecedor (R$)**")
                    gasto_fornecedor = df_base_mestre.groupby("Fornecedor")["Total"].sum().reset_index()
                    grafico_forn = alt.Chart(gasto_fornecedor).mark_bar(color='#1E88E5').encode(
                        x=alt.X('Fornecedor', sort='-y'),
                        y='Total',
                        tooltip=['Fornecedor', 'Total']
                    ).properties(height=300)
                    st.altair_chart(grafico_forn, use_container_width=True)
                
                with col_graf2:
                    st.markdown("**Status Atual das Entregas (Qtd. Itens)**")
                    status_contagem = df_base_mestre["Situação"].value_counts().reset_index()
                    status_contagem.columns = ["Situação", "Quantidade"]
                    
                    grafico_status = alt.Chart(status_contagem).mark_bar(color="#28a745").encode(
                        x=alt.X("Situação", sort="-y"),
                        y="Quantidade",
                        tooltip=["Situação", "Quantidade"]
                    ).properties(height=300)
                    st.altair_chart(grafico_status, use_container_width=True)
            
            st.markdown("---")
            st.subheader("📋 Controle de Itens e Requisições por Fornecedor")

            with st.expander("🎯 Conferir ou Alterar Sub Item de um Material da NC (Classificação Inteligente com IA)", expanded=False):
                itens_nc_ajuste = banco_dados[nc_selecionada_vis].get("itens", [])
                if itens_nc_ajuste:
                    opcoes_itens_nc = [f"Item {it.get('Item', 1)} - {it.get('Nome', '')[:50]} (Subitem Atual: {it.get('Subitem', 'S/ Subitem')})" for it in itens_nc_ajuste]
                    it_selecionado_para_ajuste = st.selectbox("Selecione o Item da NC para Consultar / Ajustar:", opcoes_itens_nc, key=f"sel_it_ajuste_{nc_selecionada_vis}")
                    
                    idx_it_ajuste = opcoes_itens_nc.index(it_selecionado_para_ajuste)
                    item_obj_ajuste = itens_nc_ajuste[idx_it_ajuste]
                    nome_item_alvo = item_obj_ajuste.get('Nome', '')
                    
                    # Painel de IA (Gemini)
                    chave_ia_sessao = f"ia_sub_{nc_selecionada_vis}_{idx_it_ajuste}"
                    sugestao_ia_atual = st.session_state.get(chave_ia_sessao) or _cache_classificacao_ia.get(f"{nd_vinculada}_{nome_item_alvo.strip().lower()}")
                    
                    c_ia1, c_ia2 = st.columns([1, 2])
                    with c_ia1:
                        if st.button("✨ Sugerir com IA (Gemini)", key=f"btn_ia_sub_{nc_selecionada_vis}_{idx_it_ajuste}", use_container_width=True, help="Usa a inteligência artificial Gemini para analisar a finalidade contábil do item e sugerir o subitem exato do SIAFI"):
                            with st.spinner("Classificando com Inteligência Artificial (Gemini)..."):
                                res_ia = classificar_subitem_com_ia(nd_vinculada, nome_item_alvo)
                                if res_ia:
                                    st.session_state[chave_ia_sessao] = res_ia
                                    st.toast(f"IA recomendou o Subitem {res_ia['subitem']}!")
                                    st.rerun()
                                else:
                                    st.warning("Não foi possível conectar à IA no momento. Usando correspondências por regras.")
                    
                    with c_ia2:
                        if sugestao_ia_atual:
                            st.info(f"🤖 **Sugestão da IA (Gemini):** Subitem **{sugestao_ia_atual['subitem']} - {sugestao_ia_atual['nome']}**\n\n💡 *{sugestao_ia_atual.get('justificativa', '')}*")
                    
                    c_aj1, c_aj2 = st.columns([3, 1])
                    with c_aj1:
                        opcoes_sub_aj, idx_sub_aj, mapa_sub_aj = montar_opcoes_subitem(
                            nd_vinculada, 
                            nome_item_alvo, 
                            item_obj_ajuste.get('Subitem', ''),
                            sugestao_ia=sugestao_ia_atual
                        )
                        sub_sel_aj = st.selectbox(
                            "Sub Item Correspondente na Função da ND:",
                            opcoes_sub_aj,
                            index=idx_sub_aj,
                            key=f"sel_sub_aj_{nc_selecionada_vis}_{idx_it_ajuste}"
                        )
                        if sub_sel_aj == "✏️ Digitar outro código manualmente...":
                            cod_sub_novo = st.text_input("Código do Subitem (2 dígitos):", max_chars=2, key=f"man_sub_aj_{nc_selecionada_vis}_{idx_it_ajuste}").strip()
                        else:
                            cod_sub_novo = mapa_sub_aj.get(sub_sel_aj, extrair_codigo_subitem(sub_sel_aj))
                        
                        funcao_aj_txt = obter_funcao_subitem(nd_vinculada, cod_sub_novo)
                        if funcao_aj_txt:
                            st.caption(f"📖 **Função do Subitem {cod_sub_novo}:** {funcao_aj_txt}")
                    
                    with c_aj2:
                        st.write("")
                        st.write("")
                        if st.button("💾 Aplicar Subitem", type="primary", key=f"btn_salvar_sub_aj_{nc_selecionada_vis}_{idx_it_ajuste}", use_container_width=True):
                            if tipo_perfil == "Fiscal":
                                st.error("Fiscal não tem permissão para alterar itens.")
                            else:
                                item_obj_ajuste["Subitem"] = cod_sub_novo
                                salvar_dados(banco_dados)
                                st.session_state.banco = banco_dados
                                st.toast(f"Subitem do Item {item_obj_ajuste.get('Item')} atualizado para {cod_sub_novo}!")
                                st.rerun()
                else:
                    st.info("Nenhum item cadastrado nesta NC ainda.")

            if itens_nc_lista and tipo_perfil != "Fiscal":
                with st.expander("🛠️ Ações Rápidas: Excluir ou Mover Item desta NC", expanded=False):
                    c_act1, c_act2 = st.columns(2)
                    with c_act1:
                        st.markdown("##### 🗑️ Excluir Item desta NC")
                        opcoes_itens_del = {
                            f"Item {it.get('Item', 1)} - {it.get('Nome', '')[:35]} ({it.get('Fornecedor', 'N/I')}) | R$ {float(it.get('Total', 0.0)):,.2f}": it.get('_uid')
                            for it in itens_nc_lista
                        }
                        item_para_excluir_label = st.selectbox(
                            "Selecione o item que deseja excluir:",
                            list(opcoes_itens_del.keys()),
                            key=f"sel_item_del_{nc_selecionada_vis}"
                        )
                        uid_para_excluir = opcoes_itens_del.get(item_para_excluir_label)
                        confirma_del_item = st.checkbox("Confirmo a exclusão definitiva deste item", key=f"chk_del_item_{uid_para_excluir}")
                        if st.button("🗑️ Excluir Item Permanentemente", type="secondary", key=f"btn_del_item_{uid_para_excluir}"):
                            if not confirma_del_item:
                                st.error("Marque a caixa de confirmação para autorizar a exclusão.")
                            else:
                                banco_dados[nc_selecionada_vis]["itens"] = [
                                    it for it in banco_dados[nc_selecionada_vis]["itens"]
                                    if it.get("_uid") != uid_para_excluir
                                ]
                                salvar_dados(banco_dados)
                                st.session_state.banco = banco_dados
                                st.success("Item excluído com sucesso da Nota de Crédito!")
                                st.toast("Item excluído!")
                                st.rerun()

                    with c_act2:
                        st.markdown("##### 🔁 Mover Item para Outra NC")
                        outras_ncs = [k for k in banco_dados.keys() if k != "CONFIG_REQUISICAO" and k != nc_selecionada_vis and extrair_ano(k) == ano_selecionado]
                        if not outras_ncs:
                            st.caption("ℹ️ Não há outras NCs cadastradas neste ano para onde mover itens.")
                        else:
                            opcoes_itens_mover = {
                                f"Item {it.get('Item', 1)} - {it.get('Nome', '')[:35]} ({it.get('Fornecedor', 'N/I')}) | R$ {float(it.get('Total', 0.0)):,.2f}": it
                                for it in itens_nc_lista
                            }
                            item_para_mover_label = st.selectbox(
                                "Selecione o item para transferir:",
                                list(opcoes_itens_mover.keys()),
                                key=f"sel_item_mover_{nc_selecionada_vis}"
                            )
                            nc_destino_mover = st.selectbox(
                                "Selecione a NC de Destino:",
                                outras_ncs,
                                key=f"sel_nc_dest_mover_{nc_selecionada_vis}"
                            )
                            if st.button("🔁 Transferir Item para a NC Selecionada", type="primary", key=f"btn_mover_item_{nc_selecionada_vis}"):
                                item_obj = opcoes_itens_mover[item_para_mover_label]
                                banco_dados[nc_selecionada_vis]["itens"] = [
                                    it for it in banco_dados[nc_selecionada_vis]["itens"]
                                    if it.get("_uid") != item_obj.get("_uid")
                                ]
                                if "itens" not in banco_dados[nc_destino_mover]:
                                    banco_dados[nc_destino_mover]["itens"] = []
                                nd_nova = banco_dados[nc_destino_mover].get("nd", "")
                                item_obj_copia = dict(item_obj)
                                if nd_nova:
                                    item_obj_copia["Subitem"] = determinar_subitem(nd_nova, item_obj_copia.get("Nome", ""))
                                banco_dados[nc_destino_mover]["itens"].append(item_obj_copia)
                                
                                salvar_dados(banco_dados)
                                st.session_state.banco = banco_dados
                                st.success(f"Item transferido com sucesso para **{nc_destino_mover}**!")
                                st.toast(f"Item transferido para {nc_destino_mover}!")
                                st.rerun()

            config_req = banco_dados.get("CONFIG_REQUISICAO", {})
            pre_cadastro_pendente = not bool(config_req)
            
            if pre_cadastro_pendente:
                st.warning("⚠️ **Atenção:** O cabeçalho padrão da sua Seção ainda não foi configurado.")
            
            with st.expander("⚙️ Personalizar Cabeçalho, Cidade e Assinaturas (Padrão da sua Seção)", expanded=pre_cadastro_pendente):
                st.info("Preencha estes dados uma única vez para padronizar as requisições impressas.")
                with st.form("form_config_req"):
                    c1, c2 = st.columns(2)
                    with c1:
                        cfg_om = st.text_area("Nome da OM (Pode usar 2 linhas):", value=config_req.get("cabecalho_om", f"{om_user}\n(NOME HISTÓRICO DA OM)"))
                        cfg_ind = st.text_input("Indicativo do DIEx (Ex: SALC/1ºBtl):", value=config_req.get("indicativo_diex", f"SEÇÃO/{om_user}"))
                        cfg_remetente = st.text_input("Remetente (Campo 'Do:'):", value=config_req.get("remetente_do", "Chefe da Seção"))
                        cfg_cidade = st.text_input("Cidade/UF da OM (Ex: Brasília-DF):", value=config_req.get("cidade_om", "Brasília-DF"))
                    with c2:
                        cfg_ass_nome = st.text_input("Sua Assinatura (Ex: FLÁVIO - Cap):", value=config_req.get("assinatura_nome", "NOME - Posto"))
                        cfg_ass_func = st.text_input("Função de quem Assina:", value=config_req.get("assinatura_funcao", "Chefe da Seção"))
                        cfg_od_nome = st.text_input("Nome do OD (Ex: SILVA - Cel):", value=config_req.get("od_nome", "NOME DO OD - Posto"))
                        cfg_od_func = st.text_input("Função do OD:", value=config_req.get("od_funcao", f"Ordenador de Despesas do {om_user}"))
                    
                    if st.form_submit_button("💾 Salvar Novo Padrão da Seção", type="primary"):
                        banco_dados["CONFIG_REQUISICAO"] = {
                            "cabecalho_om": cfg_om, "indicativo_diex": cfg_ind, "remetente_do": cfg_remetente,
                            "cidade_om": cfg_cidade, "assinatura_nome": cfg_ass_nome, "assinatura_funcao": cfg_ass_func,
                            "od_nome": cfg_od_nome, "od_funcao": cfg_od_func
                        }
                        salvar_dados(banco_dados)
                        st.session_state.banco = banco_dados
                        st.success("Configuração atualizada com sucesso!")
                        st.rerun()
            
            def format_html_var(val, default):
                return str(val).strip() if val else default

            html_cabecalho_om = format_html_var(config_req.get("cabecalho_om"), f"{om_user}<br>(NOME HISTÓRICO)").replace("\n", "<br>")
            html_ind = format_html_var(config_req.get("indicativo_diex"), f"SEÇÃO/{om_user}")
            html_rem = format_html_var(config_req.get("remetente_do"), "Função do Remetente")
            html_cidade = format_html_var(config_req.get("cidade_om"), "Cidade-UF")
            html_ass_nome = format_html_var(config_req.get("assinatura_nome"), "NOME DO MILITAR - Posto")
            html_ass_func = format_html_var(config_req.get("assinatura_funcao"), "Função do Remetente")
            html_od_nome = format_html_var(config_req.get("od_nome"), "NOME DO OD - Posto")
            html_od_func = format_html_var(config_req.get("od_funcao"), "Ordenador de Despesas da OM")

            if not df_base_mestre.empty:
                # Aplicação do filtro de Situação dos Itens na Tab 2
                if filtro_situacao_tab2:
                    df_base_filtrada = df_base_mestre[df_base_mestre["Situação"].isin(filtro_situacao_tab2)].copy()
                else:
                    df_base_filtrada = df_base_mestre.iloc[0:0].copy()
                
                lista_fornecedores = sorted(df_base_filtrada["Fornecedor"].unique()) if not df_base_filtrada.empty else []
                houve_alteracao = False
                df_atualizado_acumulado = []
                
                if not lista_fornecedores and not df_base_mestre.empty:
                    st.info("ℹ️ Nenhum item para exibir nesta NC com o filtro de Situação selecionado (por exemplo, todos os itens já constam como 'Recebido'). Altere as opções no filtro de Situação acima para visualizá-los.")
                
                for i, forn in enumerate(lista_fornecedores):
                    col_titulo, col_btn_baixa = st.columns([3, 1])
                    with col_titulo:
                        st.markdown(f"### 🏢 Fornecedor: **{forn}**")
                    
                    if tipo_perfil != "Fiscal":
                        with col_btn_baixa:
                            st.write("") 
                            if st.button(f"✅ Receber todos os itens", key=f"btn_lote_{nc_selecionada_vis}_{i}", use_container_width=True):
                                for it_bd in banco_dados[nc_selecionada_vis]["itens"]:
                                    if it_bd.get("Fornecedor") == forn:
                                        it_bd["Situação"] = "Recebido"
                                salvar_dados(banco_dados)
                                st.session_state.banco = banco_dados
                                st.toast(f"Itens de {forn} marcados como Recebidos!")
                                st.rerun()
                                
                    df_forn_atual = df_base_filtrada[df_base_filtrada["Fornecedor"] == forn].sort_values(by="Item").reset_index(drop=True)
                    for col_str in ["Nome", "Subitem", "Fornecedor", "CNPJ", "Pregão", "Ata", "UASG"]:
                        if col_str in df_forn_atual.columns:
                            df_forn_atual[col_str] = df_forn_atual[col_str].fillna("").astype(str)
                    if "Situação" in df_forn_atual.columns:
                        df_forn_atual["Situação"] = df_forn_atual["Situação"].fillna("Planejamento").astype(str).str.strip()
                        df_forn_atual["Situação"] = df_forn_atual["Situação"].apply(
                            lambda s: s if s in ["Planejamento", "Aguardando entrega", "Recebido"] else "Planejamento"
                        )
                    
                    doc_info = banco_dados[nc_selecionada_vis].get("doc_info", {})
                    info_forn = doc_info.get(forn, {"diex": "", "eb": "", "data": "", "assunto": "", "empenho": ""})

                    with st.expander(f"📄 GERAR REQUISIÇÃO: {forn} (Preencher e Imprimir)", expanded=False):
                        with st.form(f"form_req_{forn}_{i}"):
                            col_req1, col_req2 = st.columns(2)
                            with col_req1:
                                diex_val = st.text_input("Nº do DIEx:", value=info_forn.get("diex", ""))
                                eb_val = st.text_input("Nº do EB (Processo/Documento):", value=info_forn.get("eb", ""))
                            with col_req2:
                                data_val = st.text_input(f"Data (Ex: 08 de setembro de {ano_selecionado}):", value=info_forn.get("data", ""))
                                assunto_val = st.text_input("Assunto (Ex: materiais de construção):", value=info_forn.get("assunto", ""))
                            
                            st.markdown("---")
                            st.markdown("##### 📦 Controle de Depósito e Almoxarifado (Pós-Empenho)")
                            empenho_val = st.text_input("Nº da Nota de Empenho (NE):", value=info_forn.get("empenho", ""), key=f"ne_deposito_{forn}_{i}")
                            
                            btn_salvar_req = st.form_submit_button("💾 Salvar Dados da Requisição e Depósito", type="primary")
                            
                            if btn_salvar_req:
                                if "doc_info" not in banco_dados[nc_selecionada_vis]:
                                    banco_dados[nc_selecionada_vis]["doc_info"] = {}
                                banco_dados[nc_selecionada_vis]["doc_info"][forn] = {
                                    "diex": diex_val, "eb": eb_val, "data": data_val, "assunto": assunto_val, "empenho": empenho_val
                                }
                                salvar_dados(banco_dados)
                                st.session_state.banco = banco_dados
                                st.success("Dados salvos e atualizados!")
                                st.rerun()
                        
                        if info_forn.get("empenho"):
                            st.success(f"📦 **Depósito Vinculado:** DIEx nº **{info_forn.get('diex', 'S/N')}** ➔ NE: **{info_forn.get('empenho')}**")

                        diex_display = info_forn.get("diex", "") if info_forn.get("diex", "") else "______"
                        eb_display = info_forn.get("eb", "") if info_forn.get("eb", "") else "_________________"
                        data_display = info_forn.get("data", "") if info_forn.get("data", "") else f"____ de _______________ de {ano_selecionado}"
                        assunto_display = info_forn.get("assunto", "") if info_forn.get("assunto", "") else "______________________"
                        local_display = html_cidade
                        
                        linhas_tabela_html = ""
                        soma_total_forn = 0.0
                        pregao_atual = df_forn_atual["Pregão"].iloc[0] if not df_forn_atual.empty else ""
                        uasg_atual = df_forn_atual["UASG"].iloc[0] if not df_forn_atual.empty else ""
                        cnpj_atual = df_forn_atual["CNPJ"].iloc[0] if not df_forn_atual.empty else ""
                        
                        for _, row in df_forn_atual.iterrows():
                            v_unit = float(row['Valor Unitário'])
                            qtd = int(row['Qtd'])
                            v_total = v_unit * qtd
                            soma_total_forn += v_total
                            
                            v_unit_str = f"R$ {v_unit:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                            v_total_str = f"R$ {v_total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                            
                            subitem_val = str(row.get('Subitem', '') or '').strip()
                            if not subitem_val:
                                subitem_val = determinar_subitem(nd_vinculada, row.get('Nome', ''))
                            
                            linhas_tabela_html += f"""
                            <tr>
                                <td>{row['Item']}</td>
                                <td>{subitem_val}</td>
                                <td style="text-align: left; padding-left: 5px;">{row['Nome']}</td>
                                <td>{qtd}</td>
                                <td>{v_unit_str}</td>
                                <td>{v_total_str}</td>
                            </tr>
                            """
                            
                        total_geral_str = f"R$ {soma_total_forn:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                        
                        html_template = f"""
                        <html>
                        <head>
                        <style>
                            @media print {{
                                @page {{ margin: 0; }} 
                                body {{ padding: 2cm; background-color: white; }} 
                                .no-print {{ display: none !important; }}
                                .editable-doc {{ box-shadow: none !important; border: none !important; padding: 0 !important; max-width: 100%; margin: 0 !important; }}
                                .quebra-pagina {{ page-break-before: always; }}
                            }}
                            body {{ font-family: 'Times New Roman', Times, serif; color: black; background-color: #f8f9fa; margin: 0; }}
                            .editable-doc {{
                                padding: 40px; background-color: white; max-width: 800px; margin: 20px auto; 
                                border: 1px solid #ccc; box-shadow: 2px 2px 10px #aaa;
                            }}
                            table.borda, .borda th, .borda td {{
                                border: 1px solid black; border-collapse: collapse;
                            }}
                            .borda th, .borda td {{ padding: 5px; text-align: center; }}
                            .separador-tela {{
                                border-top: 2px dashed #ccc; color: #999; text-align: center; margin: 40px 0;
                                padding-top: 10px; font-size: 12px; font-family: Arial, sans-serif;
                            }}
                        </style>
                        </head>
                        <body>
                        <div class="no-print" style="text-align: center; margin-bottom: 20px; padding-top: 20px;">
                            <button onclick="window.print()" style="padding: 10px 20px; font-size: 16px; cursor: pointer; background-color: #28a745; color: white; border: none; border-radius: 5px; font-weight: bold;">
                                🖨️ Imprimir / Salvar como PDF
                            </button>
                        </div>
                    
                        <div class="editable-doc">
                            <table style="width: 100%; border: none;">
                                <tr style="border: none;">
                                    <td style="width: 30%; border: none;"></td>
                                    <td style="width: 40%; border: none; text-align: center; vertical-align: top;">
                                        <img src="https://upload.wikimedia.org/wikipedia/commons/b/bf/Coat_of_arms_of_Brazil.svg" width="80">
                                    </td>
                                    <td style="width: 30%; border: none; text-align: center; vertical-align: top; font-weight: bold; font-size: 14px; line-height: 1.2;">
                                        VISTO<br><br>_________________<br>Fisc Adm
                                    </td>
                                </tr>
                            </table>
                            
                            <div style="text-align: center; line-height: 1.2;">
                                <b>MINISTÉRIO DA DEFESA</b><br>
                                <b>EXÉRCITO BRASILEIRO</b><br>
                                <b>{html_cabecalho_om}</b>
                            </div>
                            <br>
                            
                            <table style="width: 100%; border: none;">
                                <tr style="border: none;">
                                    <td style="border: none; text-align: left; padding: 0;">DIEx nº {diex_display} - {html_ind}<br>EB: {eb_display}</td>
                                    <td style="border: none; text-align: right; padding: 0;">{local_display}, {data_display}.</td>
                                </tr>
                            </table>
                            <br>
                            <div style="line-height: 1.5;">
                                <b>Do:</b> {html_rem}<br>
                                <b>Ao:</b> Sr Fiscal Administrativo<br>
                                <b>Assunto:</b> aquisição de {assunto_display}
                            </div>
                            <br>
                            <div style="text-align: justify; text-indent: 30px; line-height: 1.5;">
                                1. Nos termos contidos na lei 14.133/2021, solicito-vos providências junto ao Ordenador de Despesas no sentido de aprovar o empenho da despesa para aquisição de material, com os respectivos recursos e destinos:
                            </div>
                            <div style="margin-left: 30px; line-height: 1.5; margin-top: 10px;">
                                <b>PI:</b> {pi_vinculado}; &nbsp;&nbsp;&nbsp; <b>ND:</b> {nd_vinculada}<br>
                                <b>Edital de Pregão:</b> {pregao_atual} / <b>UASG:</b> {uasg_atual} / <b>Tipo de Empenho:</b> Ordinário<br>
                                <b>Empresa:</b> {cnpj_atual} – {forn}
                            </div>
                            <br>
                            <table class="borda" style="width: 100%;">
                                <tr style="font-weight: bold; background-color: #f2f2f2;">
                                    <td>Item</td><td>Sub Item</td><td>Nomenclatura</td><td>Qtd</td><td>Valor Unitário</td><td>Valor Total</td>
                                </tr>
                                {linhas_tabela_html}
                                <tr style="font-weight: bold;">
                                    <td colspan="5">TOTAL</td><td>{total_geral_str}</td>
                                </tr>
                            </table>
                            <br>
                            <div style="text-align: justify; text-indent: 30px; line-height: 1.5;">
                                2. O material solicitado deverá ser empenhado na empresa vencedora do item acima citado, proveniente de seu respectivo Pregão Eletrônico.
                            </div>
                            <br><br>
                            <div style="text-align: center; line-height: 1.2;">
                                <b>{html_ass_nome}</b><br>
                                {html_ass_func}
                            </div>
                            
                            <div class="separador-tela no-print">
                                ✂️ --- QUEBRA DE PÁGINA --- ✂️
                            </div>
                            
                            <div class="quebra-pagina" style="padding-top: 10px; line-height: 1.5; font-size: 14px;">
                                <b>DESPACHO DO OD:</b><br>
                                1. Autorizo a aquisição do material solicitado no número 1);<br>
                                2. Empregar os recursos orçamentários do PI e ND indicados;<br>
                                3. A SALC inicie os procedimentos legais, conforme legislação em vigor para empenho da despesa.<br>
                                <br><br>
                                <div style="text-align: center; line-height: 1.2;">
                                    <b>{html_od_nome}</b><br>
                                    {html_od_func}
                                </div>
                            </div>
                        </div>
                        </body>
                        </html>
                        """
                        components.html(html_template, height=800, scrolling=True)
                    
                    cfg_colunas = {
                        "Item": st.column_config.NumberColumn("Item", min_value=1, step=1, required=True),
                        "Subitem": st.column_config.TextColumn("Sub Item", help="Subitem da despesa (2 últimos dígitos da ND)", max_chars=10),
                        "Nome": st.column_config.TextColumn("Nome", required=True),
                        "Qtd": st.column_config.NumberColumn("Qtd", min_value=0, step=1, required=True),
                        "Valor Unitário": st.column_config.NumberColumn("Valor Unitário", min_value=0.0, step=0.01, format="R$ %.2f", required=True),
                        "Total": st.column_config.NumberColumn("Total", format="R$ %.2f"),
                        "UASG": st.column_config.TextColumn("UASG"),
                        "Pregão": st.column_config.TextColumn("Pregão"),
                        "Ata": st.column_config.TextColumn("Ata"),
                        "Fornecedor": st.column_config.TextColumn("Fornecedor"),
                        "CNPJ": st.column_config.TextColumn("CNPJ"),
                        "Situação": st.column_config.SelectboxColumn(
                            "Situação",
                            options=["Planejamento", "Aguardando entrega", "Recebido"],
                            required=True,
                            help="Clique para selecionar a Situação do Item"
                        )
                    }
                    ordem_col = ["Item", "Subitem", "Nome", "Qtd", "Valor Unitário", "Total", "Situação", "Fornecedor", "CNPJ", "Pregão", "Ata", "UASG"]
                    
                    if tipo_perfil == "Fiscal":
                        st.dataframe(df_forn_atual, column_order=ordem_col, column_config=cfg_colunas, hide_index=True, use_container_width=True)
                        total_desse_forn = df_forn_atual["Total"].sum()
                        st.markdown(f"""
                        <div style="display: flex; justify-content: flex-end; margin-top: 8px; margin-bottom: 16px;">
                            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.04); display: flex; gap: 10px; align-items: baseline;">
                                <span style="font-size: 13px; font-weight: 700; color: #64748b; text-transform: uppercase;">Total {forn}:</span>
                                <span style="font-size: 18px; font-weight: 800; color: #1e3a29;">R$ {total_desse_forn:,.2f}</span>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                    
                    else:
                        df_editado_forn = st.data_editor(
                            df_forn_atual, column_order=ordem_col, column_config=cfg_colunas, disabled=["Total"], 
                            num_rows="dynamic", use_container_width=True, hide_index=True,
                            key=f"editor_forn_{nc_selecionada_vis}_{forn.replace(' ', '_')}_{i}"
                        )
                        
                        cols_cmp = [c for c in df_forn_atual.columns if c not in ["Total", "_uid"]]
                        dict_antigo = df_forn_atual[cols_cmp].fillna("").to_dict("records")
                        dict_novo = df_editado_forn[cols_cmp].fillna("").to_dict("records")
                        
                        if dict_antigo != dict_novo:
                            houve_alteracao = True
                        
                        v_unit_num = pd.to_numeric(df_editado_forn["Valor Unitário"], errors="coerce").fillna(0.0)
                        qtd_num = pd.to_numeric(df_editado_forn["Qtd"], errors="coerce").fillna(0).astype(int)
                        df_editado_forn["Total"] = v_unit_num * qtd_num
                        total_desse_forn = df_editado_forn["Total"].sum()
                        
                        st.markdown(f"""
                        <div style="display: flex; justify-content: flex-end; margin-top: 8px; margin-bottom: 16px;">
                            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.04); display: flex; gap: 10px; align-items: baseline;">
                                <span style="font-size: 13px; font-weight: 700; color: #64748b; text-transform: uppercase;">Total {forn}:</span>
                                <span style="font-size: 18px; font-weight: 800; color: #1e3a29;">R$ {total_desse_forn:,.2f}</span>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                        st.write("") 
                        
                        df_atualizado_acumulado.append((forn, df_forn_atual, df_editado_forn))
                
                if tipo_perfil != "Fiscal" and houve_alteracao:
                    uids_excluidos = set()
                    uids_adicionados_ou_atualizados = {}
                    
                    for forn_nome, df_original, df_edit in df_atualizado_acumulado:
                        uids_orig = set(df_original["_uid"].dropna().unique()) if "_uid" in df_original.columns else set()
                        uids_novos = set(df_edit["_uid"].dropna().unique()) if "_uid" in df_edit.columns else set()
                        
                        uids_excluidos.update(uids_orig - uids_novos)
                        
                        for r in df_edit.to_dict(orient="records"):
                            uid_item = r.get("_uid")
                            if not uid_item or pd.isna(uid_item) or str(uid_item).strip() == "":
                                uid_item = f"it_{nc_selecionada_vis}_{uuid.uuid4().hex[:8]}"
                            
                            qtd_val = int(pd.to_numeric(r.get("Qtd", 0), errors="coerce") or 0)
                            v_unit_val = float(pd.to_numeric(r.get("Valor Unitário", 0.0), errors="coerce") or 0.0)
                            total_val = qtd_val * v_unit_val
                            
                            dados_salvar = {
                                "_uid": uid_item,
                                "Item": int(pd.to_numeric(r.get("Item", 1), errors="coerce") or 1),
                                "Subitem": str(r.get("Subitem", "") or "").strip(),
                                "Nome": str(r.get("Nome", "") or "").strip(),
                                "Qtd": qtd_val,
                                "Valor Unitário": v_unit_val,
                                "Total": total_val,
                                "Situação": str(r.get("Situação", "Planejamento") or "Planejamento"),
                                "Fornecedor": str(r.get("Fornecedor", forn_nome) or forn_nome).strip().upper(),
                                "CNPJ": formatar_cnpj(str(r.get("CNPJ", "") or "")),
                                "Pregão": str(r.get("Pregão", "") or ""),
                                "Ata": str(r.get("Ata", "") or ""),
                                "UASG": str(r.get("UASG", "") or "")
                            }
                            uids_adicionados_ou_atualizados[uid_item] = dados_salvar
                    
                    nova_lista_itens = []
                    for it_bd in banco_dados[nc_selecionada_vis]["itens"]:
                        uid_bd = it_bd.get("_uid")
                        if uid_bd in uids_excluidos:
                            continue
                        if uid_bd in uids_adicionados_ou_atualizados:
                            nova_lista_itens.append(uids_adicionados_ou_atualizados.pop(uid_bd))
                        else:
                            nova_lista_itens.append(it_bd)
                    
                    for novo_uid, novo_obj in uids_adicionados_ou_atualizados.items():
                        nova_lista_itens.append(novo_obj)
                    
                    banco_dados[nc_selecionada_vis]["itens"] = nova_lista_itens
                    salvar_dados(banco_dados)
                    st.session_state.banco = banco_dados
                    st.toast("✅ Alterações salvas com sucesso!")
                    st.rerun()
    else:
         st.info("Nenhuma NC cadastrada para este ano nesta seção.")

# =====================================================================
# ABA 3: VISÃO GLOBAL ANUAL
# =====================================================================
with tab_visao_global:
    # Estado da sessão para controlar exibição do relatório anual oficial
    if "exibir_relatorio_anual" not in st.session_state:
        st.session_state["exibir_relatorio_anual"] = False

    # 1. Coleta e consolidação de dados orçamentários do ano selecionado
    lista_ncs_ano = []
    lista_itens_ano = []
    
    if tipo_perfil == "Fiscal" and secao_ativa == OPCAO_TODAS_SECOES:
        sub_titulo_vg = f"🌐 Visão Corporativa da OM ({om_user}) - Todas as Seções • Exercício {ano_selecionado}"
        try:
            resp_todas_secoes = supabase.table("dados").select("*").like("id", f"{om_user}_%").execute()
            for linha in (resp_todas_secoes.data or []):
                sec_id = str(linha.get("id", "")).replace(f"{om_user}_", "")
                banco_secao_laco = linha.get("ncs", {})
                if isinstance(banco_secao_laco, dict):
                    for nc, dados_nc in banco_secao_laco.items():
                        if nc != "CONFIG_REQUISICAO" and isinstance(dados_nc, dict) and extrair_ano(nc) == ano_selecionado:
                            v_rec = float(dados_nc.get("valor_recebido") or 0.0)
                            nd_nc = str(dados_nc.get("nd") or "Não informada").strip()
                            pi_nc = str(dados_nc.get("pi") or "-").strip()
                            itens_nc = dados_nc.get("itens", []) or []
                            
                            tot_gasto_nc = 0.0
                            for idx_it, item in enumerate(itens_nc):
                                try:
                                    qtd_it = int(float(item.get("Qtd") or 0))
                                except Exception:
                                    qtd_it = 0
                                try:
                                    v_unit_it = float(item.get("Valor Unitário") or 0.0)
                                except Exception:
                                    v_unit_it = 0.0
                                try:
                                    tot_it = float(item.get("Total") or (qtd_it * v_unit_it))
                                except Exception:
                                    tot_it = qtd_it * v_unit_it
                                
                                tot_gasto_nc += tot_it
                                sub_it = str(item.get("Subitem") or "").strip()
                                if not sub_it:
                                    sub_it = determinar_subitem(nd_nc, str(item.get("Nome") or ""))
                                
                                sit_it = str(item.get("Situação") or "Planejamento").strip()
                                if sit_it not in ["Recebido", "Aguardando entrega", "Planejamento"]:
                                    sit_it = "Planejamento"
                                
                                lista_itens_ano.append({
                                    "Item": int(item.get("Item") or (idx_it + 1)),
                                    "NC": nc,
                                    "ND": nd_nc,
                                    "PI": pi_nc,
                                    "Subitem": sub_it,
                                    "Nome": str(item.get("Nome") or "Item sem nome").strip(),
                                    "Qtd": qtd_it,
                                    "Valor Unitário": v_unit_it,
                                    "Total": tot_it,
                                    "Situação": sit_it,
                                    "Fornecedor": str(item.get("Fornecedor") or "-").strip(),
                                    "CNPJ": str(item.get("CNPJ") or "-").strip(),
                                    "Pregão": str(item.get("Pregão") or "-").strip(),
                                    "Ata": str(item.get("Ata") or "-").strip(),
                                    "UASG": str(item.get("UASG") or "-").strip(),
                                    "Seção": sec_id
                                })
                            
                            lista_ncs_ano.append({
                                "NC": nc,
                                "ND": nd_nc,
                                "PI": pi_nc,
                                "Valor Recebido": v_rec,
                                "Total Empenhado": tot_gasto_nc,
                                "Saldo": v_rec - tot_gasto_nc,
                                "Qtd Itens": len(itens_nc),
                                "Seção": sec_id
                            })
        except Exception as e_coleta:
            st.error(f"Erro ao consolidar dados da OM: {e_coleta}")
    else:
        sub_titulo_vg = f"📊 Painel Gerencial de Recursos e Aquisições - Seção: {secao_ativa} • Exercício {ano_selecionado}"
        if ncs_do_ano:
            for nc in ncs_do_ano:
                dados_nc = banco_dados.get(nc, {})
                if isinstance(dados_nc, dict):
                    v_rec = float(dados_nc.get("valor_recebido") or 0.0)
                    nd_nc = str(dados_nc.get("nd") or "Não informada").strip()
                    pi_nc = str(dados_nc.get("pi") or "-").strip()
                    itens_nc = dados_nc.get("itens", []) or []
                    
                    tot_gasto_nc = 0.0
                    for idx_it, item in enumerate(itens_nc):
                        try:
                            qtd_it = int(float(item.get("Qtd") or 0))
                        except Exception:
                            qtd_it = 0
                        try:
                            v_unit_it = float(item.get("Valor Unitário") or 0.0)
                        except Exception:
                            v_unit_it = 0.0
                        try:
                            tot_it = float(item.get("Total") or (qtd_it * v_unit_it))
                        except Exception:
                            tot_it = qtd_it * v_unit_it
                        
                        tot_gasto_nc += tot_it
                        sub_it = str(item.get("Subitem") or "").strip()
                        if not sub_it:
                            sub_it = determinar_subitem(nd_nc, str(item.get("Nome") or ""))
                        
                        sit_it = str(item.get("Situação") or "Planejamento").strip()
                        if sit_it not in ["Recebido", "Aguardando entrega", "Planejamento"]:
                            sit_it = "Planejamento"
                        
                        lista_itens_ano.append({
                            "Item": int(item.get("Item") or (idx_it + 1)),
                            "NC": nc,
                            "ND": nd_nc,
                            "PI": pi_nc,
                            "Subitem": sub_it,
                            "Nome": str(item.get("Nome") or "Item sem nome").strip(),
                            "Qtd": qtd_it,
                            "Valor Unitário": v_unit_it,
                            "Total": tot_it,
                            "Situação": sit_it,
                            "Fornecedor": str(item.get("Fornecedor") or "-").strip(),
                            "CNPJ": str(item.get("CNPJ") or "-").strip(),
                            "Pregão": str(item.get("Pregão") or "-").strip(),
                            "Ata": str(item.get("Ata") or "-").strip(),
                            "UASG": str(item.get("UASG") or "-").strip(),
                            "Seção": secao_ativa
                        })
                    
                    lista_ncs_ano.append({
                        "NC": nc,
                        "ND": nd_nc,
                        "PI": pi_nc,
                        "Valor Recebido": v_rec,
                        "Total Empenhado": tot_gasto_nc,
                        "Saldo": v_rec - tot_gasto_nc,
                        "Qtd Itens": len(itens_nc),
                        "Seção": secao_ativa
                    })

    df_ncs_ano = pd.DataFrame(lista_ncs_ano) if lista_ncs_ano else pd.DataFrame(columns=["NC", "ND", "PI", "Valor Recebido", "Total Empenhado", "Saldo", "Qtd Itens", "Seção"])
    df_itens_ano = pd.DataFrame(lista_itens_ano) if lista_itens_ano else pd.DataFrame(columns=["Item", "NC", "ND", "PI", "Subitem", "Nome", "Qtd", "Valor Unitário", "Total", "Situação", "Fornecedor", "CNPJ", "Pregão", "Ata", "UASG", "Seção"])

    # Cálculos estatísticos consolidados
    total_recebido_ano = float(df_ncs_ano["Valor Recebido"].sum()) if not df_ncs_ano.empty else 0.0
    total_empenhado_ano = float(df_itens_ano["Total"].sum()) if not df_itens_ano.empty else 0.0
    saldo_ano = total_recebido_ano - total_empenhado_ano
    pct_exec = (total_empenhado_ano / total_recebido_ano * 100) if total_recebido_ano > 0 else 0.0
    total_itens_cadastrados = len(df_itens_ano)
    total_qtd_unidades = int(df_itens_ano["Qtd"].sum()) if not df_itens_ano.empty else 0

    # Funções para Geração Oficial de Documentos (Excel com Separação por NC + AutoFiltro Fixo e PDF A4 Paisagem)
    def gerar_excel_anual_completo(om_nome, secao_nome, ano_exercicio, ncs_lista, itens_lista, total_rec, total_emp, saldo_disp, pct_e, tot_itens, tot_qtd):
        import io
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Itens Adquiridos"
        ws.views.sheetView[0].showGridLines = True
        ws.sheet_properties.outlinePr.summaryBelow = True

        cor_militar = "1E3A29"
        cor_nc_banner = "D1E7DD"
        cor_nc_subtotal = "E2EFE7"

        # Paleta de 10 faixas bem distintas por NC (mantém a separação visual clara mesmo quando o AutoFiltro oculta banners/espaços)
        paleta_ncs = [
            {"row": "E2F3E7", "badge": "A7DFB9", "badge_txt": "14532D"},  # Verde Menta
            {"row": "DCEEFB", "badge": "93C5FD", "badge_txt": "1E3A8A"},  # Azul Celeste
            {"row": "FEF3C7", "badge": "FCD34D", "badge_txt": "78350F"},  # Âmbar Suave
            {"row": "F3E8FF", "badge": "D8B4FE", "badge_txt": "581C87"},  # Lilás Lavanda
            {"row": "CFFAFE", "badge": "67E8F9", "badge_txt": "164E63"},  # Ciano Água
            {"row": "FFEDD5", "badge": "FDBA74", "badge_txt": "7C2D12"},  # Pêssego
            {"row": "FCE7F3", "badge": "F9A8D4", "badge_txt": "831843"},  # Rosa Suave
            {"row": "E0E7FF", "badge": "A5B4FC", "badge_txt": "312E81"},  # Índigo
            {"row": "ECFCCB", "badge": "BEF264", "badge_txt": "365314"},  # Oliva Claro
            {"row": "E2E8F0", "badge": "94A3B8", "badge_txt": "0F172A"},  # Cinza Azulado
        ]

        font_titulo = Font(name="Arial", size=13, bold=True, color=cor_militar)
        font_subtitulo = Font(name="Arial", size=11, bold=True, color="1E293B")
        font_meta = Font(name="Arial", size=9, italic=True, color="475569")
        font_card_rotulo = Font(name="Arial", size=8, bold=True, color="64748B")
        font_card_valor = Font(name="Arial", size=11, bold=True, color=cor_militar)
        font_header_tab = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        font_item_qtd = Font(name="Arial", size=9, bold=True, color="0F5132")
        font_nc_banner = Font(name="Arial", size=9.5, bold=True, color=cor_militar)
        font_nc_sub = Font(name="Arial", size=9.5, bold=True, color=cor_militar)
        font_total = Font(name="Arial", size=10, bold=True, color="000000")

        fill_header = PatternFill(start_color=cor_militar, end_color=cor_militar, fill_type="solid")
        fill_card = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
        fill_nc_banner = PatternFill(start_color=cor_nc_banner, end_color=cor_nc_banner, fill_type="solid")
        fill_nc_sub = PatternFill(start_color=cor_nc_subtotal, end_color=cor_nc_subtotal, fill_type="solid")

        side_thin = Side(style="thin", color="94A3B8")
        side_sep_top = Side(style="medium", color=cor_militar)
        border_thin = Border(left=side_thin, right=side_thin, top=side_thin, bottom=side_thin)
        border_nc_banner = Border(left=side_thin, right=side_thin, top=side_sep_top, bottom=side_thin)
        border_nc_first = Border(left=side_thin, right=side_thin, top=side_sep_top, bottom=side_thin)
        border_nc_last = Border(left=side_thin, right=side_thin, top=side_thin, bottom=side_sep_top)
        border_nc_single = Border(left=side_thin, right=side_thin, top=side_sep_top, bottom=side_sep_top)
        border_nc_sub = Border(left=side_thin, right=side_thin, top=side_thin, bottom=side_sep_top)
        border_total = Border(
            top=Side(style="thin", color="000000"),
            bottom=Side(style="double", color="000000")
        )

        # 1. Cabeçalho Oficial no topo da Aba Principal
        ws["A1"] = "MINISTÉRIO DA DEFESA - EXÉRCITO BRASILEIRO"
        ws["A1"].font = font_titulo
        ws["A2"] = f"RELATÓRIO ANUAL DE AQUISIÇÕES E MATERIAIS ADQUIRIDOS - EXERCÍCIO {ano_exercicio}"
        ws["A2"].font = font_subtitulo
        ws["A3"] = f"Organização Militar: {om_nome} | Seção: {secao_nome} | NCs: {len(ncs_lista)} | Total de Itens: {tot_itens} ({tot_qtd:,} unidades)"
        ws["A3"].font = font_meta

        # 2. Cartões de Resumo Executivo
        cards = [
            ("TOTAL CONCEDIDO (R$)", f"R$ {total_rec:,.2f}"),
            ("TOTAL EMPENHADO (R$)", f"R$ {total_emp:,.2f}"),
            ("SALDO DISPONÍVEL (R$)", f"R$ {saldo_disp:,.2f}"),
            ("TAXA DE EXECUÇÃO", f"{pct_e:.1f}%"),
            ("TOTAL DE ITENS", f"{tot_itens}"),
            ("UNIDADES ADQUIRIDAS", f"{tot_qtd:,}")
        ]
        for idx_c, (rot, val) in enumerate(cards, 1):
            col_let = get_column_letter(idx_c)
            c_rot = ws[f"{col_let}5"]
            c_rot.value = rot
            c_rot.font = font_card_rotulo
            c_rot.fill = fill_card
            c_rot.alignment = Alignment(horizontal="center", vertical="center")
            c_rot.border = border_thin

            c_val = ws[f"{col_let}6"]
            c_val.value = val
            c_val.font = font_card_valor
            c_val.fill = fill_card
            c_val.alignment = Alignment(horizontal="center", vertical="center")
            c_val.border = border_thin

        # 3. Cabeçalho da Tabela de Itens (Linha Verde Fixa com AutoFiltro)
        colunas_itens = [
            "Item", "Nota de Crédito", "ND", "PI", "Subitem",
            "Descrição do Material / Serviço", "Quantidade (Qtd)",
            "Valor Unitário (R$)", "Valor Total (R$)", "Situação",
            "Fornecedor", "CNPJ", "Pregão", "Ata", "Seção"
        ]
        for idx_col, col_nome in enumerate(colunas_itens, 1):
            c = ws.cell(row=8, column=idx_col, value=col_nome)
            c.font = font_header_tab
            c.fill = fill_header
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border_thin
        ws.row_dimensions[8].height = 28

        # 4. Agrupamento por NC mantendo separação própria (e faixa colorida distinta por NC que sobrevive a qualquer AutoFiltro)
        nc_meta_map = {str(n.get("NC", "")): n for n in (ncs_lista or [])}
        itens_por_nc: Dict[str, List[Dict]] = {}
        ordem_ncs: List[str] = []
        for n_obj in (ncs_lista or []):
            nc_k = str(n_obj.get("NC", "")).strip()
            if nc_k and nc_k not in itens_por_nc:
                itens_por_nc[nc_k] = []
                ordem_ncs.append(nc_k)
        for it in (itens_lista or []):
            nc_k = str(it.get("NC", "")).strip() or "Sem NC"
            if nc_k not in itens_por_nc:
                itens_por_nc[nc_k] = []
                ordem_ncs.append(nc_k)
            itens_por_nc[nc_k].append(it)

        ncs_com_itens = [k for k in ordem_ncs if itens_por_nc.get(k)]
        linha_atual = 9
        ultima_linha_dados = 8

        for idx_nc_blk, nc_k in enumerate(ncs_com_itens):
            grupo_itens = sorted(
                itens_por_nc[nc_k],
                key=lambda x: int(x.get("Item", 0)) if str(x.get("Item", "")).isdigit() else 999999
            )
            meta_nc = nc_meta_map.get(nc_k, {})
            nd_blk = str(meta_nc.get("ND") or grupo_itens[0].get("ND") or "-").strip()
            pi_blk = str(meta_nc.get("PI") or grupo_itens[0].get("PI") or "-").strip()
            sec_blk = str(meta_nc.get("Seção") or grupo_itens[0].get("Seção") or secao_nome).strip()
            v_rec_blk = float(meta_nc.get("Valor Recebido") or 0.0)
            v_emp_itens = sum(float(x.get("Total", 0.0)) for x in grupo_itens)
            v_emp_blk = float(meta_nc.get("Total Empenhado") or v_emp_itens)
            v_sal_blk = float(meta_nc.get("Saldo") if meta_nc.get("Saldo") is not None else (v_rec_blk - v_emp_blk))

            tema_nc = paleta_ncs[idx_nc_blk % len(paleta_ncs)]
            fill_nc_grupo = PatternFill(start_color=tema_nc["row"], end_color=tema_nc["row"], fill_type="solid")
            fill_nc_badge = PatternFill(start_color=tema_nc["badge"], end_color=tema_nc["badge"], fill_type="solid")
            font_nc_badge = Font(name="Arial", size=9.5, bold=True, color=tema_nc["badge_txt"])

            # Linha Banner Separadora da NC (sem mesclar células para preservar o AutoFiltro intacto)
            ws.cell(row=linha_atual, column=1, value="NC").alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=2, value=nc_k).alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=3, value=nd_blk).alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=4, value=pi_blk).alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=5, value="-").alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(
                row=linha_atual,
                column=6,
                value=f"BLOCO NC {nc_k}  |  Concedido: R$ {v_rec_blk:,.2f}  |  Empenhado: R$ {v_emp_blk:,.2f}  |  Saldo: R$ {v_sal_blk:,.2f}  ({len(grupo_itens)} itens)"
            ).alignment = Alignment(horizontal="left", vertical="center")
            ws.cell(row=linha_atual, column=15, value=sec_blk).alignment = Alignment(horizontal="center", vertical="center")
            for col_i in range(1, 16):
                c_b = ws.cell(row=linha_atual, column=col_i)
                c_b.font = font_nc_badge if col_i == 2 else font_nc_banner
                c_b.fill = fill_nc_badge if col_i == 2 else fill_nc_banner
                c_b.border = border_nc_banner
            ws.row_dimensions[linha_atual].height = 22
            linha_atual += 1

            linha_ini_nc = linha_atual
            qtd_itens_blk = len(grupo_itens)

            for pos_it, it in enumerate(grupo_itens):
                ws.cell(row=linha_atual, column=1, value=it.get("Item", pos_it + 1)).alignment = Alignment(horizontal="center", vertical="center")
                c_nc_cell = ws.cell(row=linha_atual, column=2, value=str(it.get("NC", nc_k)))
                c_nc_cell.alignment = Alignment(horizontal="center", vertical="center")

                ws.cell(row=linha_atual, column=3, value=str(it.get("ND", nd_blk))).alignment = Alignment(horizontal="center", vertical="center")
                ws.cell(row=linha_atual, column=4, value=str(it.get("PI", pi_blk))).alignment = Alignment(horizontal="center", vertical="center")
                ws.cell(row=linha_atual, column=5, value=str(it.get("Subitem", ""))).alignment = Alignment(horizontal="center", vertical="center")

                c_nome = ws.cell(row=linha_atual, column=6, value=str(it.get("Nome", "")))
                c_nome.alignment = Alignment(horizontal="left", vertical="center")

                c_qtd = ws.cell(row=linha_atual, column=7, value=int(it.get("Qtd", 0)))
                c_qtd.font = font_item_qtd
                c_qtd.alignment = Alignment(horizontal="center", vertical="center")
                c_qtd.number_format = "#,##0"

                c_vu = ws.cell(row=linha_atual, column=8, value=float(it.get("Valor Unitário", 0.0)))
                c_vu.alignment = Alignment(horizontal="right", vertical="center")
                c_vu.number_format = "R$ #,##0.00"

                c_tot = ws.cell(row=linha_atual, column=9, value=float(it.get("Total", 0.0)))
                c_tot.font = Font(name="Arial", size=9, bold=True)
                c_tot.alignment = Alignment(horizontal="right", vertical="center")
                c_tot.number_format = "R$ #,##0.00"

                ws.cell(row=linha_atual, column=10, value=str(it.get("Situação", ""))).alignment = Alignment(horizontal="center", vertical="center")
                ws.cell(row=linha_atual, column=11, value=str(it.get("Fornecedor", ""))).alignment = Alignment(horizontal="left", vertical="center")
                ws.cell(row=linha_atual, column=12, value=str(it.get("CNPJ", ""))).alignment = Alignment(horizontal="center", vertical="center")
                ws.cell(row=linha_atual, column=13, value=str(it.get("Pregão", ""))).alignment = Alignment(horizontal="center", vertical="center")
                ws.cell(row=linha_atual, column=14, value=str(it.get("Ata", ""))).alignment = Alignment(horizontal="center", vertical="center")
                ws.cell(row=linha_atual, column=15, value=str(it.get("Seção", sec_blk))).alignment = Alignment(horizontal="center", vertical="center")

                if qtd_itens_blk == 1:
                    borda_it = border_nc_single
                elif pos_it == 0:
                    borda_it = border_nc_first
                elif pos_it == qtd_itens_blk - 1:
                    borda_it = border_nc_last
                else:
                    borda_it = border_thin

                for col_i in range(1, 16):
                    cell_i = ws.cell(row=linha_atual, column=col_i)
                    cell_i.border = borda_it
                    if col_i == 2:
                        cell_i.fill = fill_nc_badge
                        cell_i.font = font_nc_badge
                    else:
                        cell_i.fill = fill_nc_grupo

                ws.row_dimensions[linha_atual].outline_level = 1
                ws.row_dimensions[linha_atual].height = 20
                linha_atual += 1

            linha_fim_nc = linha_atual - 1

            # Subtotal dinâmico da NC (SUBTOTAL recalcula automaticamente quando o usuário usa o AutoFiltro!)
            ws.cell(row=linha_atual, column=1, value="SUBTOTAL").alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=2, value=nc_k).alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=3, value=nd_blk).alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=4, value=pi_blk).alignment = Alignment(horizontal="center", vertical="center")
            ws.cell(row=linha_atual, column=6, value=f"Subtotal da NC {nc_k} ({qtd_itens_blk} itens)").alignment = Alignment(horizontal="left", vertical="center")

            c_sub_qtd = ws.cell(row=linha_atual, column=7, value=f"=SUBTOTAL(9,G{linha_ini_nc}:G{linha_fim_nc})")
            c_sub_qtd.alignment = Alignment(horizontal="center", vertical="center")
            c_sub_qtd.number_format = "#,##0"

            c_sub_tot = ws.cell(row=linha_atual, column=9, value=f"=SUBTOTAL(9,I{linha_ini_nc}:I{linha_fim_nc})")
            c_sub_tot.alignment = Alignment(horizontal="right", vertical="center")
            c_sub_tot.number_format = "R$ #,##0.00"

            ws.cell(row=linha_atual, column=15, value=sec_blk).alignment = Alignment(horizontal="center", vertical="center")
            for col_i in range(1, 16):
                c_s = ws.cell(row=linha_atual, column=col_i)
                c_s.font = font_nc_badge if col_i == 2 else font_nc_sub
                c_s.fill = fill_nc_badge if col_i == 2 else fill_nc_sub
                c_s.border = border_nc_sub
            ws.row_dimensions[linha_atual].height = 20
            ultima_linha_dados = linha_atual
            linha_atual += 1

            # Linha espaçadora visual entre NCs (dentro do AutoFilter explícito, sem interromper o filtro)
            if idx_nc_blk < len(ncs_com_itens) - 1:
                ws.row_dimensions[linha_atual].height = 10
                ultima_linha_dados = linha_atual
                linha_atual += 1

        # 5. Linha de Total Geral Consolidado (usa SUBTOTAL para acompanhar o filtro sem somar subtotais intermediários)
        if linha_atual == 9:
            linha_atual = 9
        ws.cell(row=linha_atual, column=1, value="TOTAL CONSOLIDADO").alignment = Alignment(horizontal="center", vertical="center")
        ws.cell(row=linha_atual, column=6, value=f"{len(itens_lista)} Itens Adquiridos em {len(ncs_com_itens)} NCs").font = font_total

        c_sum_qtd = ws.cell(row=linha_atual, column=7, value=f"=SUBTOTAL(9,G9:G{ultima_linha_dados})" if ultima_linha_dados >= 9 else 0)
        c_sum_qtd.font = Font(name="Arial", size=10, bold=True, color="0F5132")
        c_sum_qtd.alignment = Alignment(horizontal="center", vertical="center")
        c_sum_qtd.number_format = "#,##0"

        c_sum_tot = ws.cell(row=linha_atual, column=9, value=f"=SUBTOTAL(9,I9:I{ultima_linha_dados})" if ultima_linha_dados >= 9 else 0)
        c_sum_tot.font = Font(name="Arial", size=10, bold=True, color=cor_militar)
        c_sum_tot.alignment = Alignment(horizontal="right", vertical="center")
        c_sum_tot.number_format = "R$ #,##0.00"

        for col_i in range(1, 16):
            cell_tot = ws.cell(row=linha_atual, column=col_i)
            cell_tot.font = font_total
            cell_tot.border = border_total

        # Fixa o AutoFiltro na linha verde (Linha 8) cobrindo todos os blocos até a última NC e congela o cabeçalho
        ws.auto_filter.ref = f"A8:O{max(8, ultima_linha_dados)}"
        ws.freeze_panes = "A9"

        larguras = {
            "A": 10, "B": 18, "C": 12, "D": 12, "E": 12,
            "F": 48, "G": 18, "H": 18, "I": 18, "J": 20,
            "K": 28, "L": 20, "M": 14, "N": 14, "O": 14
        }
        for col_l, w in larguras.items():
            ws.column_dimensions[col_l].width = w

        # Aba 2: Relação de Notas de Crédito (também com AutoFiltro e cabeçalho fixo)
        ws2 = wb.create_sheet(title="Notas de Crédito")
        ws2.views.sheetView[0].showGridLines = True
        ws2["A1"] = f"Relação de Notas de Crédito - Exercício {ano_exercicio}"
        ws2["A1"].font = font_titulo
        colunas_nc = ["Nota de Crédito", "ND", "PI", "Qtd Itens", "Valor Recebido (R$)", "Total Empenhado (R$)", "Saldo (R$)", "% Execução", "Seção"]
        for idx_col, h in enumerate(colunas_nc, 1):
            cell_h = ws2.cell(row=3, column=idx_col, value=h)
            cell_h.font = font_header_tab
            cell_h.fill = fill_header
            cell_h.alignment = Alignment(horizontal="center", vertical="center")
            cell_h.border = border_thin

        for idx_nc, nc_obj in enumerate(ncs_lista, 4):
            ws2.cell(row=idx_nc, column=1, value=str(nc_obj.get("NC", ""))).alignment = Alignment(horizontal="center")
            ws2.cell(row=idx_nc, column=2, value=str(nc_obj.get("ND", ""))).alignment = Alignment(horizontal="center")
            ws2.cell(row=idx_nc, column=3, value=str(nc_obj.get("PI", ""))).alignment = Alignment(horizontal="center")
            ws2.cell(row=idx_nc, column=4, value=int(nc_obj.get("Qtd Itens", 0))).alignment = Alignment(horizontal="center")

            c_rec = ws2.cell(row=idx_nc, column=5, value=float(nc_obj.get("Valor Recebido", 0.0)))
            c_rec.number_format = "R$ #,##0.00"
            c_rec.alignment = Alignment(horizontal="right")

            c_emp = ws2.cell(row=idx_nc, column=6, value=float(nc_obj.get("Total Empenhado", 0.0)))
            c_emp.number_format = "R$ #,##0.00"
            c_emp.alignment = Alignment(horizontal="right")

            c_sal = ws2.cell(row=idx_nc, column=7, value=float(nc_obj.get("Saldo", 0.0)))
            c_sal.number_format = "R$ #,##0.00"
            c_sal.alignment = Alignment(horizontal="right")

            v_rec_n = float(nc_obj.get("Valor Recebido", 0.0))
            v_emp_n = float(nc_obj.get("Total Empenhado", 0.0))
            pct_n = (v_emp_n / v_rec_n * 100) if v_rec_n > 0 else 0.0
            ws2.cell(row=idx_nc, column=8, value=f"{pct_n:.1f}%").alignment = Alignment(horizontal="center")
            ws2.cell(row=idx_nc, column=9, value=str(nc_obj.get("Seção", ""))).alignment = Alignment(horizontal="center")

            for col_i in range(1, 10):
                ws2.cell(row=idx_nc, column=col_i).border = border_thin

        ws2.auto_filter.ref = f"A3:I{3 + len(ncs_lista)}"
        ws2.freeze_panes = "A4"

        for col_l in ["A", "B", "C", "D", "E", "F", "G", "H", "I"]:
            ws2.column_dimensions[col_l].width = 18

        buf_excel_out = io.BytesIO()
        wb.save(buf_excel_out)
        buf_excel_out.seek(0)
        return buf_excel_out.getvalue()

    def gerar_pdf_anual_completo(om_nome, secao_nome, ano_exercicio, ncs_lista, itens_lista, total_rec, total_emp, saldo_disp, pct_e, tot_itens, tot_qtd, cfg_req):
        import io, html
        from reportlab.lib.pagesizes import landscape, A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors

        buf_pdf_out = io.BytesIO()
        doc = SimpleDocTemplate(
            buf_pdf_out,
            pagesize=landscape(A4),
            leftMargin=20,
            rightMargin=20,
            topMargin=20,
            bottomMargin=20
        )

        styles = getSampleStyleSheet()
        cor_primaria = colors.HexColor("#1E3A29")
        cor_fundo_cinza = colors.HexColor("#F8FAFC")
        cor_linha = colors.HexColor("#CBD5E1")
        cor_nc_hdr = colors.HexColor("#D1E7DD")
        cor_nc_sub = colors.HexColor("#E2EFE7")

        style_top1 = ParagraphStyle('Top1', parent=styles['Normal'], fontSize=8.5, fontName='Helvetica-Bold', alignment=1, textColor=colors.HexColor('#475569'))
        style_top2 = ParagraphStyle('Top2', parent=styles['Normal'], fontSize=11, fontName='Helvetica-Bold', alignment=1, textColor=colors.black)
        style_top3 = ParagraphStyle('Top3', parent=styles['Normal'], fontSize=8, alignment=1, textColor=colors.HexColor('#64748B'))
        style_titulo = ParagraphStyle('Tit', parent=styles['Heading1'], fontSize=13, fontName='Helvetica-Bold', alignment=1, textColor=cor_primaria, spaceAfter=3)
        style_sub = ParagraphStyle('Sub', parent=styles['Normal'], fontSize=8, alignment=1, textColor=colors.HexColor('#475569'), spaceAfter=8)

        style_sec_tit = ParagraphStyle('SecTit', parent=styles['Normal'], fontSize=9, fontName='Helvetica-Bold', textColor=cor_primaria, spaceAfter=4)
        style_nc_blk = ParagraphStyle('NcBlk', parent=styles['Normal'], fontSize=8, fontName='Helvetica-Bold', textColor=cor_primaria)

        style_th = ParagraphStyle('TH', parent=styles['Normal'], fontSize=7.5, fontName='Helvetica-Bold', alignment=1, textColor=colors.white)
        style_td = ParagraphStyle('TD', parent=styles['Normal'], fontSize=7, leading=9, textColor=colors.black)
        style_td_c = ParagraphStyle('TDC', parent=styles['Normal'], fontSize=7, leading=9, alignment=1, textColor=colors.black)
        style_td_r = ParagraphStyle('TDR', parent=styles['Normal'], fontSize=7, leading=9, alignment=2, textColor=colors.black)
        style_td_b_r = ParagraphStyle('TDBR', parent=styles['Normal'], fontSize=7.5, fontName='Helvetica-Bold', alignment=2, textColor=cor_primaria)
        style_td_b_c = ParagraphStyle('TDBC', parent=styles['Normal'], fontSize=7.5, fontName='Helvetica-Bold', alignment=1, textColor=colors.HexColor('#0F5132'))

        story = []

        # 1. Cabeçalho Militar
        story.append(Paragraph("MINISTÉRIO DA DEFESA", style_top1))
        story.append(Paragraph("EXÉRCITO BRASILEIRO", style_top2))
        story.append(Paragraph(html.escape(f"{om_nome} • {secao_nome}"), style_top3))
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"RELATÓRIO ANUAL DE GESTÃO ORÇAMENTÁRIA E AQUISIÇÕES - EXERCÍCIO {ano_exercicio}", style_titulo))
        data_emissao = _agora_brasilia().strftime("%d/%m/%Y às %H:%M")
        story.append(Paragraph(f"Documento Consolidado emitido em {data_emissao}", style_sub))

        # 2. Resumo de Recursos
        story.append(Paragraph("1. BALANÇO DE RECURSOS ORÇAMENTÁRIOS CONCEDIDOS E EXECUTADOS", style_sec_tit))
        resumo_data = [
            [
                Paragraph("Total Concedido em NCs", style_top1),
                Paragraph("Total Empenhado / Alocado", style_top1),
                Paragraph("Saldo Disponível", style_top1),
                Paragraph("Taxa de Execução", style_top1),
                Paragraph("Itens / Descrições", style_top1),
                Paragraph("Unidades Adquiridas", style_top1)
            ],
            [
                Paragraph(f"R$ {total_rec:,.2f}", style_td_b_c),
                Paragraph(f"R$ {total_emp:,.2f}", style_td_b_c),
                Paragraph(f"R$ {saldo_disp:,.2f}", style_td_b_c),
                Paragraph(f"{pct_e:.1f}%", style_td_b_c),
                Paragraph(f"{tot_itens}", style_td_b_c),
                Paragraph(f"{tot_qtd:,} unid.", style_td_b_c)
            ]
        ]
        t_resumo = Table(resumo_data, colWidths=[133, 133, 133, 133, 133, 133])
        t_resumo.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#E2E8F0")),
            ('BACKGROUND', (0,1), (-1,1), cor_fundo_cinza),
            ('GRID', (0,0), (-1,-1), 0.5, cor_linha),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
            ('TOPPADDING', (0,0), (-1,-1), 4),
        ]))
        story.append(t_resumo)
        story.append(Spacer(1, 8))

        # 3. Tabela de Notas de Crédito
        if ncs_lista:
            story.append(Paragraph(f"2. NOTAS DE CRÉDITO DO EXERCÍCIO ({len(ncs_lista)} NCs)", style_sec_tit))
            nc_rows = [[
                Paragraph("Nota de Crédito", style_th),
                Paragraph("ND", style_th),
                Paragraph("PI", style_th),
                Paragraph("Qtd Itens", style_th),
                Paragraph("Valor Concedido", style_th),
                Paragraph("Total Empenhado", style_th),
                Paragraph("Saldo Disponível", style_th),
                Paragraph("Execução", style_th),
                Paragraph("Seção", style_th)
            ]]
            for nc_o in ncs_lista:
                v_r = float(nc_o.get("Valor Recebido", 0.0))
                v_e = float(nc_o.get("Total Empenhado", 0.0))
                v_s = float(nc_o.get("Saldo", 0.0))
                p_e = (v_e / v_r * 100) if v_r > 0 else 0.0
                nc_rows.append([
                    Paragraph(html.escape(str(nc_o.get("NC", ""))), style_td_c),
                    Paragraph(html.escape(str(nc_o.get("ND", ""))), style_td_c),
                    Paragraph(html.escape(str(nc_o.get("PI", ""))), style_td_c),
                    Paragraph(str(nc_o.get("Qtd Itens", 0)), style_td_c),
                    Paragraph(f"R$ {v_r:,.2f}", style_td_r),
                    Paragraph(f"R$ {v_e:,.2f}", style_td_r),
                    Paragraph(f"R$ {v_s:,.2f}", style_td_r),
                    Paragraph(f"{p_e:.1f}%", style_td_c),
                    Paragraph(html.escape(str(nc_o.get("Seção", ""))), style_td_c)
                ])
            t_ncs = Table(nc_rows, colWidths=[95, 60, 60, 50, 110, 110, 110, 60, 125], repeatRows=1)
            t_ncs.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), cor_primaria),
                ('GRID', (0,0), (-1,-1), 0.5, cor_linha),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, cor_fundo_cinza]),
                ('TOPPADDING', (0,0), (-1,-1), 2),
                ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ]))
            story.append(t_ncs)
            story.append(Spacer(1, 8))

        # 4. Listagem Completa de Itens Adquiridos Separados por Nota de Crédito (NC)
        story.append(Paragraph(f"3. LISTAGEM DE ITENS ADQUIRIDOS NO ANO SEPARADOS POR NOTA DE CRÉDITO ({len(itens_lista)} ITENS • {tot_qtd:,} UNIDADES)", style_sec_tit))

        nc_meta_pdf = {str(n.get("NC", "")): n for n in (ncs_lista or [])}
        pdf_itens_nc: Dict[str, List[Dict]] = {}
        pdf_ordem_ncs: List[str] = []
        for n_obj in (ncs_lista or []):
            nc_k = str(n_obj.get("NC", "")).strip()
            if nc_k and nc_k not in pdf_itens_nc:
                pdf_itens_nc[nc_k] = []
                pdf_ordem_ncs.append(nc_k)
        for it_o in (itens_lista or []):
            nc_k = str(it_o.get("NC", "")).strip() or "Sem NC"
            if nc_k not in pdf_itens_nc:
                pdf_itens_nc[nc_k] = []
                pdf_ordem_ncs.append(nc_k)
            pdf_itens_nc[nc_k].append(it_o)

        for nc_k in pdf_ordem_ncs:
            grupo_pdf = sorted(
                pdf_itens_nc.get(nc_k, []),
                key=lambda x: int(x.get("Item", 0)) if str(x.get("Item", "")).isdigit() else 999999
            )
            if not grupo_pdf:
                continue
            meta_nc = nc_meta_pdf.get(nc_k, {})
            nd_blk = str(meta_nc.get("ND") or grupo_pdf[0].get("ND") or "-").strip()
            pi_blk = str(meta_nc.get("PI") or grupo_pdf[0].get("PI") or "-").strip()
            v_rec_blk = float(meta_nc.get("Valor Recebido") or 0.0)
            v_emp_sub_pdf = sum(float(x.get("Total", 0.0)) for x in grupo_pdf)
            v_emp_blk = float(meta_nc.get("Total Empenhado") or v_emp_sub_pdf)
            v_sal_blk = float(meta_nc.get("Saldo") if meta_nc.get("Saldo") is not None else (v_rec_blk - v_emp_blk))
            qtd_blk = sum(int(x.get("Qtd", 0)) for x in grupo_pdf)

            t_hdr_nc = Table(
                [[Paragraph(
                    html.escape(f"NC {nc_k}  |  ND: {nd_blk}  |  PI: {pi_blk}  |  Concedido: R$ {v_rec_blk:,.2f}  |  Empenhado NC: R$ {v_emp_blk:,.2f}  |  Saldo: R$ {v_sal_blk:,.2f}"),
                    style_nc_blk
                )]],
                colWidths=[802]
            )
            t_hdr_nc.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,-1), cor_nc_hdr),
                ('BOX', (0,0), (-1,-1), 0.75, cor_primaria),
                ('LEFTPADDING', (0,0), (-1,-1), 6),
                ('TOPPADDING', (0,0), (-1,-1), 3),
                ('BOTTOMPADDING', (0,0), (-1,-1), 3),
            ]))

            itens_rows = [[
                Paragraph("Item", style_th),
                Paragraph("NC", style_th),
                Paragraph("ND", style_th),
                Paragraph("Subitem", style_th),
                Paragraph("Descrição do Material / Serviço", style_th),
                Paragraph("Qtd", style_th),
                Paragraph("Valor Unit.", style_th),
                Paragraph("Total (R$)", style_th),
                Paragraph("Situação", style_th),
                Paragraph("Fornecedor", style_th),
                Paragraph("Pregão / Ata", style_th)
            ]]
            for it_o in grupo_pdf:
                vu = float(it_o.get("Valor Unitário", 0.0))
                tot = float(it_o.get("Total", 0.0))
                qtd = int(it_o.get("Qtd", 0))
                itens_rows.append([
                    Paragraph(str(it_o.get("Item", "")), style_td_c),
                    Paragraph(html.escape(str(it_o.get("NC", ""))), style_td_c),
                    Paragraph(html.escape(str(it_o.get("ND", ""))), style_td_c),
                    Paragraph(html.escape(str(it_o.get("Subitem", ""))), style_td_c),
                    Paragraph(html.escape(str(it_o.get("Nome", ""))), style_td),
                    Paragraph(f"<b>{qtd}</b>", style_td_b_c),
                    Paragraph(f"R$ {vu:,.2f}", style_td_r),
                    Paragraph(f"R$ {tot:,.2f}", style_td_b_r),
                    Paragraph(html.escape(str(it_o.get("Situação", ""))), style_td_c),
                    Paragraph(html.escape(str(it_o.get("Fornecedor", ""))), style_td),
                    Paragraph(html.escape(str(it_o.get("Pregão", ""))), style_td_c)
                ])

            itens_rows.append([
                Paragraph("SUB", style_td_b_c),
                Paragraph(html.escape(nc_k), style_td_b_c),
                Paragraph("", style_td_c),
                Paragraph("", style_td_c),
                Paragraph(f"<b>Subtotal NC {html.escape(nc_k)} ({len(grupo_pdf)} itens)</b>", style_td),
                Paragraph(f"<b>{qtd_blk:,}</b>", style_td_b_c),
                Paragraph("", style_td_r),
                Paragraph(f"<b>R$ {v_emp_sub_pdf:,.2f}</b>", style_td_b_r),
                Paragraph("", style_td_c),
                Paragraph("", style_td),
                Paragraph("", style_td_c)
            ])

            t_nc_itens = Table(itens_rows, colWidths=[25, 65, 55, 50, 215, 42, 65, 75, 60, 95, 55], repeatRows=1)
            t_nc_itens.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), cor_primaria),
                ('BACKGROUND', (0,-1), (-1,-1), cor_nc_sub),
                ('GRID', (0,0), (-1,-1), 0.5, cor_linha),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('ROWBACKGROUNDS', (0,1), (-1,-2), [colors.white, cor_fundo_cinza]),
                ('TOPPADDING', (0,0), (-1,-1), 2),
                ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ]))
            story.append(t_hdr_nc)
            story.append(t_nc_itens)
            story.append(Spacer(1, 7))

        # Linha final de Total Geral Consolidado
        t_tot_geral = Table([[
            Paragraph("TOTAL GERAL CONSOLIDADO", style_th),
            Paragraph(f"<b>{len(itens_lista)} Itens</b>", style_th),
            Paragraph(f"<b>{tot_qtd:,} Unidades</b>", style_th),
            Paragraph(f"<b>R$ {total_emp:,.2f}</b>", style_th)
        ]], colWidths=[410, 120, 120, 152])
        t_tot_geral.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), cor_primaria),
            ('GRID', (0,0), (-1,-1), 0.5, cor_primaria),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 4),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ]))
        story.append(t_tot_geral)
        story.append(Spacer(1, 14))

        # 5. Assinaturas
        n_chefe = cfg_req.get("assinatura_nome", "Chefe da Seção")
        f_chefe = cfg_req.get("assinatura_funcao", f"Chefe da {secao_nome}")
        n_od = cfg_req.get("od_nome", "Ordenador de Despesas")
        f_od = cfg_req.get("od_funcao", "Ordenador de Despesas")

        t_ass = Table([
            [
                Paragraph(f"<br/><br/>________________________________________<br/><b>{html.escape(n_chefe)}</b><br/>{html.escape(f_chefe)}", style_td_c),
                Paragraph(f"<br/><br/>________________________________________<br/><b>{html.escape(n_od)}</b><br/>{html.escape(f_od)}", style_td_c)
            ]
        ], colWidths=[400, 400])
        story.append(KeepTogether([
            Paragraph("Certifico a exatidão das informações financeiras e das quantidades adquiridas deste relatório anual.", style_sub),
            t_ass
        ]))

        doc.build(story)
        buf_pdf_out.seek(0)
        return buf_pdf_out.getvalue()

    # Prepara arquivos para download imediato em Base64 (imunes a bloqueios de cookies e proxies)
    import base64
    bytes_excel_anual = None
    bytes_pdf_anual = None
    b64_pdf = ""
    b64_excel = ""
    nome_arquivo_pdf = f"Relatorio_Anual_{ano_selecionado}_{om_user}_{secao_ativa}.pdf".replace(" ", "_").replace("º", "o").replace("/", "_")
    nome_arquivo_excel = f"Relatorio_Anual_Itens_{ano_selecionado}_{om_user}_{secao_ativa}.xlsx".replace(" ", "_").replace("º", "o").replace("/", "_")

    if lista_itens_ano or lista_ncs_ano:
        try:
            bytes_excel_anual = gerar_excel_anual_completo(
                om_user, secao_ativa, ano_selecionado,
                lista_ncs_ano, lista_itens_ano,
                total_recebido_ano, total_empenhado_ano, saldo_ano, pct_exec,
                total_itens_cadastrados, total_qtd_unidades
            )
            if bytes_excel_anual:
                b64_excel = base64.b64encode(bytes_excel_anual).decode("utf-8")
        except Exception as e_xls:
            print("Erro ao gerar Excel anual:", e_xls)

        try:
            cfg_req_atual = banco_dados.get("CONFIG_REQUISICAO", {}) if isinstance(banco_dados, dict) else {}
            bytes_pdf_anual = gerar_pdf_anual_completo(
                om_user, secao_ativa, ano_selecionado,
                lista_ncs_ano, lista_itens_ano,
                total_recebido_ano, total_empenhado_ano, saldo_ano, pct_exec,
                total_itens_cadastrados, total_qtd_unidades,
                cfg_req_atual
            )
            if bytes_pdf_anual:
                b64_pdf = base64.b64encode(bytes_pdf_anual).decode("utf-8")
        except Exception as e_pdf:
            print("Erro ao gerar PDF anual:", e_pdf)

    # Cabeçalho da Visão Global e Botões Principais de Ação
    col_vg1, col_vg2, col_vg3, col_vg4 = st.columns([2.6, 1.2, 1.1, 1.1])
    with col_vg1:
        st.subheader(sub_titulo_vg)
        st.caption(f"Exercício de **{ano_selecionado}** • **{len(df_ncs_ano)}** Notas de Crédito ativas • **{total_itens_cadastrados}** itens cadastrados ({total_qtd_unidades} unidades adquiridas)")
    
    with col_vg2:
        rotulo_btn_rel = "❌ Fechar Relatório" if st.session_state.get("exibir_relatorio_anual", False) else "📑 Ver Relatório Anual"
        if st.button(rotulo_btn_rel, type="primary", use_container_width=True, key="btn_toggle_relatorio_anual"):
            st.session_state["exibir_relatorio_anual"] = not st.session_state.get("exibir_relatorio_anual", False)
            st.rerun()

    with col_vg3:
        if b64_pdf:
            st.markdown(f"""
            <a href="data:application/pdf;base64,{b64_pdf}" download="{nome_arquivo_pdf}"
               style="display: flex; align-items: center; justify-content: center; gap: 6px; background-color: #1e3a29; color: #ffffff !important; font-weight: 700; font-size: 13px; padding: 0 12px; height: 38px; border-radius: 8px; text-decoration: none; box-shadow: 0 2px 4px rgba(0,0,0,0.15); border: 1px solid #14271c; width: 100%; box-sizing: border-box; text-align: center; cursor: pointer;">
               📥 Baixar PDF
            </a>
            """, unsafe_allow_html=True)

    with col_vg4:
        if b64_excel:
            st.markdown(f"""
            <a href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64_excel}" download="{nome_arquivo_excel}"
               style="display: flex; align-items: center; justify-content: center; gap: 6px; background-color: #2563eb; color: #ffffff !important; font-weight: 700; font-size: 13px; padding: 0 12px; height: 38px; border-radius: 8px; text-decoration: none; box-shadow: 0 2px 4px rgba(0,0,0,0.15); border: 1px solid #1d4ed8; width: 100%; box-sizing: border-box; text-align: center; cursor: pointer;">
               📊 Baixar Excel
            </a>
            """, unsafe_allow_html=True)

    # =========================================================================
    # VISUALIZAÇÃO DO RELATÓRIO ANUAL OFICIAL (DOCUMENTO EXECUTIVO / IMPRESSÃO)
    # =========================================================================
    if st.session_state.get("exibir_relatorio_anual", False):
        data_hora_emissao = _agora_brasilia().strftime("%d/%m/%Y às %H:%M")
        
        # Banner executivo (sem nenhum onclick inline no HTML para evitar erro #231 do React)
        st.markdown(f"""
        <div style="background: linear-gradient(135deg, #1e3a29 0%, #15291d 100%); color: #ffffff; padding: 20px 24px; border-radius: 12px; margin-top: 15px; margin-bottom: 15px; box-shadow: 0 4px 15px rgba(0,0,0,0.12);">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 15px;">
                <div>
                    <span style="font-size: 11px; text-transform: uppercase; letter-spacing: 1.5px; background: rgba(255,255,255,0.18); padding: 4px 10px; border-radius: 4px; font-weight: 700;">Documento Oficial Consolidado</span>
                    <h2 style="margin: 8px 0 4px 0; font-size: 21px; font-weight: 800; color: #ffffff;">RELATÓRIO ANUAL DE EXECUÇÃO ORÇAMENTÁRIA E AQUISIÇÕES</h2>
                    <p style="margin: 0; font-size: 13px; color: #d1fae5;">Exercício Financeiro: <b>{ano_selecionado}</b> • OM: <b>{om_user}</b> • Seção: <b>{secao_ativa}</b> • Emissão: {data_hora_emissao}</p>
                </div>
                <div style="background: rgba(255,255,255,0.15); border-radius: 8px; padding: 6px 14px; font-size: 12px; font-weight: 700; color: #ffffff;">
                    {total_itens_cadastrados} itens • {total_qtd_unidades} unidades
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Barra de Ações (Download Direto de PDF e Excel via Base64 + Impressão no Navegador)
        col_act1, col_act2, col_act3 = st.columns([1.2, 1.2, 1])
        with col_act1:
            if b64_pdf:
                st.markdown(f"""
                <a href="data:application/pdf;base64,{b64_pdf}" download="{nome_arquivo_pdf}"
                   style="display: flex; align-items: center; justify-content: center; gap: 8px; background-color: #1e3a29; color: #ffffff !important; font-weight: 700; font-size: 13px; padding: 0 16px; height: 42px; border-radius: 8px; text-decoration: none; box-shadow: 0 2px 5px rgba(0,0,0,0.15); border: 1px solid #14271c; width: 100%; box-sizing: border-box; text-align: center; cursor: pointer;">
                   📥 Baixar Documento em PDF (A4 Paisagem)
                </a>
                """, unsafe_allow_html=True)
        with col_act2:
            if b64_excel:
                st.markdown(f"""
                <a href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64_excel}" download="{nome_arquivo_excel}"
                   style="display: flex; align-items: center; justify-content: center; gap: 8px; background-color: #2563eb; color: #ffffff !important; font-weight: 700; font-size: 13px; padding: 0 16px; height: 42px; border-radius: 8px; text-decoration: none; box-shadow: 0 2px 5px rgba(0,0,0,0.15); border: 1px solid #1d4ed8; width: 100%; box-sizing: border-box; text-align: center; cursor: pointer;">
                   📊 Baixar Planilha com Todos os Itens (.xlsx)
                </a>
                """, unsafe_allow_html=True)
        with col_act3:
            # Botão de impressão isolado em iframe nativo (seguro contra erro do React)
            st.components.v1.html("""
            <div style="display: flex; justify-content: flex-end; align-items: center; height: 100%;">
                <button onclick="window.parent.print()" style="background: #475569; color: white; border: none; padding: 0 16px; height: 42px; border-radius: 8px; font-weight: 700; font-size: 13px; cursor: pointer; font-family: sans-serif; box-shadow: 0 2px 5px rgba(0,0,0,0.15); width: 100%;">
                    🖨️ Imprimir Página
                </button>
            </div>
            """, height=44)

        # Visualizador direto do PDF na tela (Preview embutido)
        if b64_pdf:
            with st.expander("👁️ Visualizar PDF Formatado Diretamente na Tela (Preview)", expanded=False):
                st.markdown(f"""
                <div style="border: 1px solid #cbd5e1; border-radius: 8px; overflow: hidden; margin-top: 8px;">
                    <iframe src="data:application/pdf;base64,{b64_pdf}#view=FitH" width="100%" height="600px" style="border: none;"></iframe>
                </div>
                """, unsafe_allow_html=True)

        # Quadro 1: Indicadores e Recursos Concedidos
        st.markdown(f"""
        <div style="background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 20px; margin-bottom: 22px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.2);">
            <div style="border-bottom: 2px solid #22c55e; padding-bottom: 10px; margin-bottom: 18px;">
                <h3 style="margin: 0; font-size: 16px; font-weight: 800; color: #4ade80; text-transform: uppercase; letter-spacing: 0.5px;">
                    1. Balanço de Recursos Orçamentários e Créditos Concedidos ({ano_selecionado})
                </h3>
            </div>
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px;">
                <div style="background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 14px; text-align: center;">
                    <span style="font-size: 11px; font-weight: 700; color: #94a3b8; text-transform: uppercase;">Total Concedido em NCs</span>
                    <div style="font-size: 20px; font-weight: 800; color: #f8fafc; margin-top: 4px;">R$ {total_recebido_ano:,.2f}</div>
                    <span style="font-size: 11px; color: #94a3b8;">{len(df_ncs_ano)} Notas de Crédito</span>
                </div>
                <div style="background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 14px; text-align: center;">
                    <span style="font-size: 11px; font-weight: 700; color: #94a3b8; text-transform: uppercase;">Total Empenhado / Alocado</span>
                    <div style="font-size: 20px; font-weight: 800; color: #4ade80; margin-top: 4px;">R$ {total_empenhado_ano:,.2f}</div>
                    <span style="font-size: 11px; color: #94a3b8;">{total_itens_cadastrados} itens adquiridos</span>
                </div>
                <div style="background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 14px; text-align: center;">
                    <span style="font-size: 11px; font-weight: 700; color: #94a3b8; text-transform: uppercase;">Saldo Global Disponível</span>
                    <div style="font-size: 20px; font-weight: 800; color: {'#ef4444' if saldo_ano < 0 else '#22c55e'}; margin-top: 4px;">R$ {saldo_ano:,.2f}</div>
                    <span style="font-size: 11px; color: #94a3b8;">Remanescente para empenho</span>
                </div>
                <div style="background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 14px; text-align: center;">
                    <span style="font-size: 11px; font-weight: 700; color: #94a3b8; text-transform: uppercase;">Taxa de Execução</span>
                    <div style="font-size: 20px; font-weight: 800; color: #38bdf8; margin-top: 4px;">{pct_exec:.1f}%</div>
                    <span style="font-size: 11px; color: #94a3b8;">Índice de aproveitamento orçamentário</span>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Tabela Detalhada das Notas de Crédito
        if not df_ncs_ano.empty:
            st.markdown("##### 📋 Tabela Discriminativa de Notas de Crédito do Exercício")
            df_ncs_exibir = df_ncs_ano.copy()
            df_ncs_exibir["% Exec."] = df_ncs_exibir.apply(lambda r: f"{(r['Total Empenhado'] / r['Valor Recebido'] * 100):.1f}%" if r["Valor Recebido"] > 0 else "0.0%", axis=1)
            df_ncs_exibir["Valor Recebido (R$)"] = df_ncs_exibir["Valor Recebido"].apply(lambda x: f"R$ {x:,.2f}")
            df_ncs_exibir["Total Empenhado (R$)"] = df_ncs_exibir["Total Empenhado"].apply(lambda x: f"R$ {x:,.2f}")
            df_ncs_exibir["Saldo (R$)"] = df_ncs_exibir["Saldo"].apply(lambda x: f"R$ {x:,.2f}")
            cols_nc_view = ["NC", "ND", "PI", "Qtd Itens", "Valor Recebido (R$)", "Total Empenhado (R$)", "Saldo (R$)", "% Exec."]
            if "Seção" in df_ncs_exibir.columns and tipo_perfil == "Fiscal":
                cols_nc_view.insert(1, "Seção")
            st.dataframe(df_ncs_exibir[cols_nc_view], use_container_width=True, hide_index=True)

        # Quadro 2: Gráficos e Distribuição de Recursos
        st.markdown(f"""
        <div style="background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 20px; margin-top: 24px; margin-bottom: 22px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.2);">
            <div style="border-bottom: 2px solid #22c55e; padding-bottom: 10px; margin-bottom: 18px;">
                <h3 style="margin: 0; font-size: 16px; font-weight: 800; color: #4ade80; text-transform: uppercase; letter-spacing: 0.5px;">
                    2. Gráficos e Distribuição dos Recursos do Exercício ({ano_selecionado})
                </h3>
            </div>
        </div>
        """, unsafe_allow_html=True)

        col_g1, col_g2 = st.columns([1, 1])
        if not df_itens_ano.empty:
            with col_g1:
                st.markdown("###### 📊 Alocação por Natureza de Despesa (ND) e Status")
                df_agrup_nd = df_itens_ano.groupby(["ND", "Situação"])["Total"].sum().reset_index()
                escala_cores_rel = alt.Scale(domain=["Recebido", "Planejamento", "Aguardando entrega"], range=["#22c55e", "#3b82f6", "#ef4444"])
                graf_nd = alt.Chart(df_agrup_nd).mark_bar().encode(
                    x=alt.X("ND:N", title="Natureza de Despesa"),
                    y=alt.Y("Total:Q", title="Total Alocado (R$)"),
                    color=alt.Color("Situação:N", scale=escala_cores_rel, title="Situação"),
                    tooltip=[alt.Tooltip("ND:N"), alt.Tooltip("Situação:N"), alt.Tooltip("Total:Q", format=",.2f")]
                ).properties(height=340)
                st.altair_chart(graf_nd, use_container_width=True)
            
            with col_g2:
                st.markdown("###### 🏢 Top Fornecedores / Credores por Volume Financeiro")
                df_forn = df_itens_ano.groupby("Fornecedor")["Total"].sum().reset_index().sort_values("Total", ascending=False).head(8)
                graf_forn = alt.Chart(df_forn).mark_bar(color="#22c55e").encode(
                    x=alt.X("Total:Q", title="Valor Total (R$)"),
                    y=alt.Y("Fornecedor:N", sort="-x", title="Fornecedor"),
                    tooltip=[alt.Tooltip("Fornecedor:N"), alt.Tooltip("Total:Q", format=",.2f")]
                ).properties(height=340)
                st.altair_chart(graf_forn, use_container_width=True)

        # Quadro 3: Listagem Completa de Todos os Itens Adquiridos no Ano (com Quantidades)
        st.markdown(f"""
        <div style="background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 20px; margin-top: 24px; margin-bottom: 22px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.2);">
            <div style="border-bottom: 2px solid #22c55e; padding-bottom: 10px; margin-bottom: 18px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;">
                <h3 style="margin: 0; font-size: 16px; font-weight: 800; color: #4ade80; text-transform: uppercase; letter-spacing: 0.5px;">
                    3. Listagem Geral de Todos os Itens Adquiridos no Ano ({total_itens_cadastrados} itens • {total_qtd_unidades} unidades)
                </h3>
            </div>
        </div>
        """, unsafe_allow_html=True)

        if not df_itens_ano.empty:
            col_f1, col_f2, col_f3 = st.columns([1.1, 1.1, 1.8])
            with col_f1:
                ncs_opcoes_rel = ["Todas as NCs"] + sorted(df_itens_ano["NC"].astype(str).unique().tolist())
                nc_filtro_rel = st.selectbox("📑 Nota de Crédito (NC):", ncs_opcoes_rel, key="filtro_nc_relatorio_anual")
            with col_f2:
                sit_opcoes_rel = ["Todas as Situações"] + sorted(df_itens_ano["Situação"].astype(str).unique().tolist())
                sit_filtro_rel = st.selectbox("📌 Situação:", sit_opcoes_rel, key="filtro_sit_relatorio_anual")
            with col_f3:
                filtro_busca_item = st.text_input("🔍 Buscar item, fornecedor ou pregão:", placeholder="Digite para filtrar itens...", key="busca_itens_relatorio_anual")

            df_itens_filtrado = df_itens_ano.copy()
            if nc_filtro_rel != "Todas as NCs":
                df_itens_filtrado = df_itens_filtrado[df_itens_filtrado["NC"].astype(str) == nc_filtro_rel]
            if sit_filtro_rel != "Todas as Situações":
                df_itens_filtrado = df_itens_filtrado[df_itens_filtrado["Situação"].astype(str) == sit_filtro_rel]
            if filtro_busca_item.strip():
                termo = filtro_busca_item.strip().lower()
                df_itens_filtrado = df_itens_filtrado[
                    df_itens_filtrado["Nome"].astype(str).str.lower().str.contains(termo) |
                    df_itens_filtrado["Fornecedor"].astype(str).str.lower().str.contains(termo) |
                    df_itens_filtrado["NC"].astype(str).str.lower().str.contains(termo) |
                    df_itens_filtrado["Pregão"].astype(str).str.lower().str.contains(termo)
                ]

            tem_filtro_ativo_rel = (nc_filtro_rel != "Todas as NCs") or (sit_filtro_rel != "Todas as Situações") or bool(filtro_busca_item.strip())
            if tem_filtro_ativo_rel and not df_itens_filtrado.empty:
                itens_filtrados_lista = df_itens_filtrado.to_dict("records")
                ncs_filtradas_nomes = set(df_itens_filtrado["NC"].astype(str).tolist())
                ncs_filtradas_lista = [n for n in lista_ncs_ano if str(n.get("NC", "")) in ncs_filtradas_nomes]
                tot_itens_f = len(itens_filtrados_lista)
                tot_qtd_f = int(df_itens_filtrado["Qtd"].sum())
                tot_emp_f = float(df_itens_filtrado["Total"].sum())
                tot_rec_f = sum(float(n.get("Valor Recebido", 0.0)) for n in ncs_filtradas_lista)
                sal_f = tot_rec_f - sum(float(n.get("Total Empenhado", 0.0)) for n in ncs_filtradas_lista)
                pct_f = (tot_emp_f / tot_rec_f * 100) if tot_rec_f > 0 else 0.0

                b64_xls_f = ""
                b64_pdf_f = ""
                try:
                    bytes_xls_f = gerar_excel_anual_completo(
                        om_user, secao_ativa, ano_selecionado,
                        ncs_filtradas_lista, itens_filtrados_lista,
                        tot_rec_f, tot_emp_f, sal_f, pct_f, tot_itens_f, tot_qtd_f
                    )
                    if bytes_xls_f:
                        b64_xls_f = base64.b64encode(bytes_xls_f).decode("utf-8")
                    cfg_req_f = banco_dados.get("CONFIG_REQUISICAO", {}) if isinstance(banco_dados, dict) else {}
                    bytes_pdf_f = gerar_pdf_anual_completo(
                        om_user, secao_ativa, ano_selecionado,
                        ncs_filtradas_lista, itens_filtrados_lista,
                        tot_rec_f, tot_emp_f, sal_f, pct_f, tot_itens_f, tot_qtd_f, cfg_req_f
                    )
                    if bytes_pdf_f:
                        b64_pdf_f = base64.b64encode(bytes_pdf_f).decode("utf-8")
                except Exception as e_filt_exp:
                    print("Erro ao gerar exportação filtrada:", e_filt_exp)

                col_exp_f1, col_exp_f2 = st.columns(2)
                with col_exp_f1:
                    if b64_xls_f:
                        nome_xls_f = f"Relatorio_Filtrado_{ano_selecionado}_{om_user}.xlsx".replace(" ", "_").replace("º", "o").replace("/", "_")
                        st.markdown(f"""
                        <a href="data:application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;base64,{b64_xls_f}" download="{nome_xls_f}"
                           style="display: flex; align-items: center; justify-content: center; gap: 6px; background-color: #2563eb; color: #ffffff !important; font-weight: 700; font-size: 13px; padding: 0 12px; height: 38px; border-radius: 8px; text-decoration: none; border: 1px solid #1d4ed8; width: 100%; box-sizing: border-box;">
                           📊 Baixar Excel Filtrado ({tot_itens_f} itens separados por NC)
                        </a>
                        """, unsafe_allow_html=True)
                with col_exp_f2:
                    if b64_pdf_f:
                        nome_pdf_f = f"Relatorio_Filtrado_{ano_selecionado}_{om_user}.pdf".replace(" ", "_").replace("º", "o").replace("/", "_")
                        st.markdown(f"""
                        <a href="data:application/pdf;base64,{b64_pdf_f}" download="{nome_pdf_f}"
                           style="display: flex; align-items: center; justify-content: center; gap: 6px; background-color: #1e3a29; color: #ffffff !important; font-weight: 700; font-size: 13px; padding: 0 12px; height: 38px; border-radius: 8px; text-decoration: none; border: 1px solid #14271c; width: 100%; box-sizing: border-box;">
                           📥 Baixar PDF Filtrado ({tot_itens_f} itens separados por NC)
                        </a>
                        """, unsafe_allow_html=True)

            # Exibição na tela separada por Nota de Crédito
            if df_itens_filtrado.empty:
                st.info("Nenhum item encontrado com os filtros aplicados.")
            nc_meta_tela = {str(n.get("NC", "")): n for n in lista_ncs_ano}
            ordem_tela = [str(n.get("NC", "")) for n in lista_ncs_ano if str(n.get("NC", "")) in df_itens_filtrado["NC"].astype(str).values]
            for nc_extra in df_itens_filtrado["NC"].astype(str).unique():
                if nc_extra not in ordem_tela:
                    ordem_tela.append(nc_extra)

            for nc_t in ordem_tela:
                df_nc_sub = df_itens_filtrado[df_itens_filtrado["NC"].astype(str) == nc_t].copy()
                if df_nc_sub.empty:
                    continue
                meta_t = nc_meta_tela.get(nc_t, {})
                nd_t = str(meta_t.get("ND") or df_nc_sub["ND"].iloc[0])
                pi_t = str(meta_t.get("PI") or df_nc_sub["PI"].iloc[0])
                qtd_t = int(df_nc_sub["Qtd"].sum())
                tot_t = float(df_nc_sub["Total"].sum())
                st.markdown(f"""
                <div style="background: #142b1e; border-left: 5px solid #22c55e; border-radius: 6px; padding: 8px 14px; margin-top: 12px; margin-bottom: 6px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;">
                    <span style="font-weight: 800; color: #86efac; font-size: 13px;">📑 NC {html.escape(nc_t)} &nbsp;|&nbsp; ND: {html.escape(nd_t)} &nbsp;|&nbsp; PI: {html.escape(pi_t)}</span>
                    <span style="font-weight: 700; color: #f8fafc; font-size: 12px;">{len(df_nc_sub)} itens • {qtd_t:,} unid. • Subtotal: R$ {tot_t:,.2f}</span>
                </div>
                """, unsafe_allow_html=True)

                df_nc_exibir = df_nc_sub.copy()
                df_nc_exibir["Valor Unitário (R$)"] = df_nc_exibir["Valor Unitário"].apply(lambda x: f"R$ {x:,.2f}")
                df_nc_exibir["Total (R$)"] = df_nc_exibir["Total"].apply(lambda x: f"R$ {x:,.2f}")
                colunas_itens_view = ["Item", "NC", "ND", "Subitem", "Nome", "Qtd", "Valor Unitário (R$)", "Total (R$)", "Situação", "Fornecedor", "CNPJ", "Pregão", "Ata"]
                if "Seção" in df_nc_exibir.columns and tipo_perfil == "Fiscal":
                    colunas_itens_view.insert(2, "Seção")
                st.dataframe(df_nc_exibir[colunas_itens_view], use_container_width=True, hide_index=True)

            # Totalizador de quantidades e valores
            qtd_filtrada = int(df_itens_filtrado["Qtd"].sum())
            total_filtrado = float(df_itens_filtrado["Total"].sum())
            st.markdown(f"""
            <div style="display: flex; justify-content: flex-end; gap: 24px; background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 12px 20px; margin-top: 14px; margin-bottom: 20px;">
                <div><span style="font-size: 12px; font-weight: 700; color: #94a3b8; text-transform: uppercase;">Total de Itens:</span> <span style="font-size: 16px; font-weight: 800; color: #f8fafc;">{len(df_itens_filtrado)} itens</span></div>
                <div><span style="font-size: 12px; font-weight: 700; color: #94a3b8; text-transform: uppercase;">Total de Quantidades (Unidades):</span> <span style="font-size: 16px; font-weight: 800; color: #f8fafc;">{qtd_filtrada:,} unid.</span></div>
                <div><span style="font-size: 12px; font-weight: 700; color: #94a3b8; text-transform: uppercase;">Valor Total Financeiro:</span> <span style="font-size: 16px; font-weight: 800; color: #4ade80;">R$ {total_filtrado:,.2f}</span></div>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.info("Nenhum item adquirido foi lançado para o exercício selecionado.")

        # Quadro 4: Termo de Encerramento e Assinaturas Oficiais
        config_req_atual = banco_dados.get("CONFIG_REQUISICAO", {}) if isinstance(banco_dados, dict) else {}
        nome_chefe = config_req_atual.get("assinatura_nome", "Chefe da Seção")
        funcao_chefe = config_req_atual.get("assinatura_funcao", f"Chefe da {secao_ativa}")
        nome_od = config_req_atual.get("od_nome", "Ordenador de Despesas")
        funcao_od = config_req_atual.get("od_funcao", "Ordenador de Despesas")

        st.markdown(f"""
        <div style="background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 30px; margin-top: 25px; margin-bottom: 30px; box-shadow: 0 4px 6px -1px rgba(0,0,0,0.2);">
            <div style="text-align: center; margin-bottom: 40px;">
                <p style="font-size: 13px; color: #cbd5e1; margin: 0;">Certifico que as informações financeiras e a listagem de materiais/serviços acima consolidados refletem fielmente a execução dos créditos orçamentários do Exercício {ano_selecionado}.</p>
                <p style="font-size: 12px; color: #94a3b8; margin-top: 6px;">Quartel em {config_req_atual.get('cidade_om', 'Sede da OM')}, em {data_hora_emissao}.</p>
            </div>
            <div style="display: flex; justify-content: space-around; flex-wrap: wrap; gap: 40px; margin-top: 50px;">
                <div style="text-align: center; min-width: 250px;">
                    <div style="border-top: 1.5px solid #475569; width: 260px; margin: 0 auto 8px auto;"></div>
                    <div style="font-weight: 700; font-size: 13px; color: #f8fafc;">{nome_chefe}</div>
                    <div style="font-size: 11px; color: #94a3b8;">{funcao_chefe}</div>
                </div>
                <div style="text-align: center; min-width: 250px;">
                    <div style="border-top: 1.5px solid #475569; width: 260px; margin: 0 auto 8px auto;"></div>
                    <div style="font-weight: 700; font-size: 13px; color: #f8fafc;">{nome_od}</div>
                    <div style="font-size: 11px; color: #94a3b8;">{funcao_od}</div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("---")

    # =========================================================================
    # PAINEL GERAL (CARDS, GRÁFICOS E TABELAS EXECUTIVAS)
    # =========================================================================
    if not df_itens_ano.empty or not df_ncs_ano.empty:
        # Cards de Indicadores
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("Total Concedido em NCs", f"R$ {total_recebido_ano:,.2f}", f"{len(df_ncs_ano)} NCs ativas")
        with c2:
            st.metric("Total Empenhado / Requisitado", f"R$ {total_empenhado_ano:,.2f}", f"{total_itens_cadastrados} itens lançados")
        with c3:
            st.metric("Saldo Remanescente", f"R$ {saldo_ano:,.2f}", f"{pct_exec:.1f}% executado", delta_color="normal" if saldo_ano >= 0 else "inverse")
        with c4:
            st.metric("Unidades Físicas Adquiridas", f"{total_qtd_unidades:,}", f"{total_itens_cadastrados} descrições distintas")

        st.markdown("---")

        # Gráfico por Natureza de Despesa
        st.markdown("#### 📊 Distribuição Orçamentária por Natureza de Despesa (ND)")
        df_agrupado = df_itens_ano.groupby(["ND", "Situação"])["Total"].sum().reset_index()
        
        escala_cores = alt.Scale(domain=["Recebido", "Planejamento", "Aguardando entrega"], range=["#28a745", "#007bff", "#dc3545"])
        grafico_anual = alt.Chart(df_agrupado).mark_bar().encode(
            x=alt.X("ND:N", title="Natureza de Despesa (ND)"),
            y=alt.Y("Total:Q", title="Total (R$)"),
            color=alt.Color("Situação:N", scale=escala_cores, title="Status do Recurso"),
            tooltip=[alt.Tooltip("ND:N"), alt.Tooltip("Situação:N"), alt.Tooltip("Total:Q", format=",.2f")]
        ).properties(height=380)
        st.altair_chart(grafico_anual, use_container_width=True)

        # Tabela consolidada de Notas de Crédito
        st.markdown("#### 📑 Notas de Crédito do Exercício")
        if not df_ncs_ano.empty:
            df_nc_tab = df_ncs_ano.copy()
            df_nc_tab["% Exec."] = df_nc_tab.apply(lambda r: f"{(r['Total Empenhado'] / r['Valor Recebido'] * 100):.1f}%" if r["Valor Recebido"] > 0 else "0.0%", axis=1)
            df_nc_tab["Valor Recebido"] = df_nc_tab["Valor Recebido"].apply(lambda x: f"R$ {x:,.2f}")
            df_nc_tab["Total Empenhado"] = df_nc_tab["Total Empenhado"].apply(lambda x: f"R$ {x:,.2f}")
            df_nc_tab["Saldo"] = df_nc_tab["Saldo"].apply(lambda x: f"R$ {x:,.2f}")
            cols_show = ["NC", "ND", "PI", "Qtd Itens", "Valor Recebido", "Total Empenhado", "Saldo", "% Exec."]
            if tipo_perfil == "Fiscal" and "Seção" in df_nc_tab.columns:
                cols_show.insert(1, "Seção")
            st.dataframe(df_nc_tab[cols_show], use_container_width=True, hide_index=True)

        # Listagem Completa de Itens Adquiridos no Ano
        st.markdown(f"#### 📦 Todos os Itens Adquiridos no Ano ({total_itens_cadastrados} itens • {total_qtd_unidades} unidades)")
        filtro_item_painel = st.text_input("Filtrar itens adquiridos (nome, fornecedor, CNPJ, ata):", key="busca_itens_painel_global")
        
        df_itens_view_painel = df_itens_ano.copy()
        if filtro_item_painel.strip():
            t = filtro_item_painel.strip().lower()
            df_itens_view_painel = df_itens_view_painel[
                df_itens_view_painel["Nome"].astype(str).str.lower().str.contains(t) |
                df_itens_view_painel["Fornecedor"].astype(str).str.lower().str.contains(t) |
                df_itens_view_painel["NC"].astype(str).str.lower().str.contains(t)
            ]

        df_itens_view_painel["Valor Unitário"] = df_itens_view_painel["Valor Unitário"].apply(lambda x: f"R$ {x:,.2f}")
        df_itens_view_painel["Total"] = df_itens_view_painel["Total"].apply(lambda x: f"R$ {x:,.2f}")
        
        cols_it_show = ["Item", "NC", "ND", "Subitem", "Nome", "Qtd", "Valor Unitário", "Total", "Situação", "Fornecedor", "Pregão", "Ata"]
        if tipo_perfil == "Fiscal" and "Seção" in df_itens_view_painel.columns:
            cols_it_show.insert(2, "Seção")
        
        st.dataframe(df_itens_view_painel[cols_it_show], use_container_width=True, hide_index=True)
    else:
        st.info(f"Nenhum item ou Nota de Crédito registrados para exibição no exercício {ano_selecionado}.")

# =====================================================================
# ABA 4: CONSULTA DE PREGÕES & IMPORTAÇÃO DIRETA PARA NOTA DE CRÉDITO
# =====================================================================
with tab_consulta_pregoes:
    st.subheader("🔎 Consulta de Pregões e Atas (API Dados Abertos Compras.gov.br)")
    st.caption("Consulte os pregões/ARPs da UASG, veja saldos reais de empenho e adesão (carona) e **importe itens diretamente para suas Notas de Crédito** em 1 clique!")

    col_u1, col_u2, col_u3 = st.columns([2, 3, 2])
    with col_u1:
        uasg_busca = st.text_input("Código da UASG:", value="160001", max_chars=6, key="input_uasg_pregoes")
    with col_u2:
        ano_now = int(_ano_calendario_atual())
        lista_exercicios = [str(ano_now + 1)] + [str(ano_now - i) for i in range(6)]
        anos_pregoes = st.multiselect(
            "Exercícios (Início da Vigência das Atas):",
            options=lista_exercicios,
            default=[str(ano_now), str(ano_now - 1)],
            key="multisel_anos_pregoes"
        )
    with col_u3:
        st.write("")
        st.write("")
        btn_rodar_busca = st.button("🔍 Buscar Pregões da UASG", type="primary", use_container_width=True)

    if 'df_pregoes_busca' not in st.session_state:
        st.session_state['df_pregoes_busca'] = pd.DataFrame()
    if 'itens_carregados_pregoes' not in st.session_state:
        st.session_state['itens_carregados_pregoes'] = {}
    if 'avisos_carregamento_pregoes' not in st.session_state:
        st.session_state['avisos_carregamento_pregoes'] = {}

    if btn_rodar_busca:
        with st.spinner(f"Consultando API Compras.gov.br (Módulo ARP) para a UASG {uasg_busca}..."):
            df_pregoes_res, err_msg = extrair_pregoes_siasg(uasg_busca, anos_pregoes)
            if err_msg:
                st.error(err_msg)
            elif df_pregoes_res.empty:
                st.warning(f"Nenhum pregão/ata encontrado para a UASG {uasg_busca} nos exercícios selecionados.")
                st.session_state['df_pregoes_busca'] = pd.DataFrame()
            else:
                st.session_state['df_pregoes_busca'] = df_pregoes_res
                st.session_state['itens_carregados_pregoes'] = {}
                st.session_state['avisos_carregamento_pregoes'] = {}
                st.session_state['uasg_pesquisada'] = uasg_busca

    df_pregoes_atual = st.session_state.get('df_pregoes_busca', pd.DataFrame())

    if not df_pregoes_atual.empty:
        st.success(f"Foram encontrados **{len(df_pregoes_atual)} pregões** para a UASG **{st.session_state.get('uasg_pesquisada', uasg_busca)}**.")

        for idx_p, row_p in df_pregoes_atual.iterrows():
            chave_p = f"{row_p['UASG']}_{row_p['Nº da Licitação']}"
            obj_txt = str(row_p.get('Objeto') or 'Sem objeto informado').strip()
            with st.expander(f"📦 Pregão {row_p['Nº da Licitação']} ({row_p['Ano']}) — {obj_txt[:100]}..."):
                st.write(f"**Objeto Completo:** {obj_txt}")
                atas_str = str(row_p.get('Atas') or '').strip()
                vig_ini_str = str(row_p.get('Vigência Inicial') or '').strip()
                vig_fim_str = str(row_p.get('Vigência Final') or '').strip()
                if atas_str or vig_ini_str:
                    info_meta = []
                    if atas_str:
                        info_meta.append(f"**Atas (ARP):** {atas_str}")
                    if vig_ini_str and vig_fim_str:
                        info_meta.append(f"**Vigência:** {vig_ini_str} até {vig_fim_str}")
                    st.caption(" | ".join(info_meta))

                c_p1, c_p2 = st.columns([3, 4])
                with c_p1:
                    itens_existentes = st.session_state['itens_carregados_pregoes'].get(chave_p, [])
                    btn_rotulo = f"🔄 Recarregar Itens ({len(itens_existentes)} carregados)" if itens_existentes else "🔍 Carregar Itens e Saldos Reais"
                    btn_itens_p = st.button(btn_rotulo, key=f"btn_it_{chave_p}", type="primary" if not itens_existentes else "secondary")
                with c_p2:
                    link_pncp = str(row_p.get('Link Contratos') or '').strip()
                    if link_pncp:
                        st.markdown(f"[📋 Acessar Compra no PNCP]({link_pncp})")

                if btn_itens_p:
                    with st.spinner("Consultando SIASGnet e API Compras.gov.br em paralelo (itens, desertos, empenhos e adesões)..."):
                        diag_pregao: Dict = {}
                        itens_det = buscar_itens_com_saldo_real(
                            st.session_state.get('uasg_pesquisada', uasg_busca),
                            row_p['Nº Compra'],
                            row_p['Ano Compra'],
                            vig_min=row_p.get('Vigencia Min'),
                            vig_max=row_p.get('Vigencia Max'),
                            atas_conhecidas=row_p.get('Atas List'),
                            ata_links_map=row_p.get('Ata Links Map'),
                            ata_pncp_map=row_p.get('Ata Pncp Map'),
                            modalidade_compra=str(row_p.get('Modalidade Código') or '5'),
                            link_compra_pncp=str(row_p.get('Link Contratos') or ''),
                            diagnostico_out=diag_pregao
                        )
                        if itens_det:
                            st.session_state['itens_carregados_pregoes'][chave_p] = itens_det
                            st.session_state['avisos_carregamento_pregoes'][chave_p] = diag_pregao
                            st.rerun()
                        else:
                            st.warning("Nenhum item localizado para este pregão no SIASGnet / API Dados Abertos Compras.gov.br.")

                if chave_p in st.session_state['itens_carregados_pregoes']:
                    itens_pr = st.session_state['itens_carregados_pregoes'][chave_p]
                    if itens_pr:
                        st.markdown("---")
                        st.markdown("#### 📊 Consulta de Saldos: Aba de Adesões (Carona) e Aba da UASG")

                        diag_p = st.session_state.get('avisos_carregamento_pregoes', {}).get(chave_p, {})
                        atas_falhas_p = diag_p.get("atas_ep4_falhas") or []
                        if atas_falhas_p:
                            erros_det_p = diag_p.get("ep4_erros_detalhes") or {}
                            exemplo_err = next(iter(erros_det_p.values()), "Instabilidade / Limite de requisições")
                            st.warning(
                                f"⚠️ **Atenção:** A API do Compras.gov.br (Empenhos SIAFI) apresentou falha ou limite de requisições "
                                f"em **{len(atas_falhas_p)} de {diag_p.get('atas_total', len(atas_falhas_p))} ata(s)** "
                                f"({', '.join(atas_falhas_p[:5])}{'...' if len(atas_falhas_p) > 5 else ''}) — *{exemplo_err}*. "
                                f"Os empenhos dessas atas podem aparecer como **0** temporariamente; aguarde alguns segundos e clique em **🔄 Recarregar Itens**."
                            )

                        # Métricas resumidas do Pregão
                        tot_it = len(itens_pr)
                        tot_desertos = sum(1 for it in itens_pr if "deserto" in str(it.get("Fornecedor", "")).lower())
                        tot_homol = tot_it - tot_desertos
                        tot_aceita_ad = sum(1 for it in itens_pr if str(it.get("Aceita Adesão", "")).strip().lower() == "sim")
                        tot_saldo_ad = sum(converter_para_float(it.get("Saldo para Adesão", "0")) for it in itens_pr)
                        tot_saldo_uasg = sum(converter_para_float(it.get("Saldo p/ Empenho", "0")) for it in itens_pr)

                        c_met1, c_met2, c_met3, c_met4 = st.columns(4)
                        with c_met1:
                            st.metric("Total de Itens", f"{tot_it}", help=f"{tot_homol} com fornecedor registrado e {tot_desertos} deserto(s)/fracassado(s)")
                        with c_met2:
                            st.metric("🏛️ Saldo p/ Empenho UASG", f"{tot_saldo_uasg:,.0f} unid.", help="Total de saldo disponível para a UASG")
                        with c_met3:
                            st.metric("🤝 Saldo Remanescente Adesão", f"{tot_saldo_ad:,.0f} unid.", help="Total remanescente para novas adesões de carona")
                        with c_met4:
                            st.metric("Aceitam Adesão", f"{tot_aceita_ad} de {tot_homol or tot_it}", help="Itens que aceitam adesão (carona)")

                        resumo_infos = [
                            f"**{tot_homol}** item(ns) com fornecedor homologado no SIASGnet",
                            f"**{tot_desertos}** item(ns) marcado(s) como **Deserto / Fracassado**" if tot_desertos > 0 else "nenhum deserto",
                        ]
                        if diag_p.get("atas_total", 0) > 0:
                            resumo_infos.append(
                                f"empenhos SIAFI consultados em **{diag_p.get('atas_ep4_ok', 0)}/{diag_p.get('atas_total', 0)}** ata(s) "
                                f"(**{diag_p.get('itens_com_empenho', 0)}** item(ns) com saldo já empenhado pela UASG)"
                            )
                        st.caption("ℹ️ " + " | ".join(resumo_infos) + ".")

                        # Garantir que Valor Unitário esteja presente mesmo para itens já em cache
                        for it in itens_pr:
                            if "Valor Unitário" not in it or it["Valor Unitário"] is None or it["Valor Unitário"] == 0:
                                v_sug = it.get("Valor Unitario Sugerido", 0.0)
                                it["Valor Unitário"] = float(v_sug) if isinstance(v_sug, (int, float)) else converter_para_float(v_sug)

                        df_it_view = pd.DataFrame(itens_pr)

                        cols_v = [
                            "Item", "Descrição", "Unidade", "Valor Unitário",
                            "Qtd Registrada", "Qtd Empenhada", "Saldo p/ Empenho", 
                            "Qtd para Adesão", "Saldo para Adesão", "Aceita Adesão",
                            "Ata Vinculada", "Fornecedor", "PDF da Ata"
                        ]
                        st.dataframe(
                            df_it_view[[c for c in cols_v if c in df_it_view.columns]],
                            use_container_width=True,
                            hide_index=True,
                            column_config={
                                "Item": st.column_config.TextColumn("Item", width="small"),
                                "Descrição": st.column_config.TextColumn("Descrição"),
                                "Unidade": st.column_config.TextColumn("Und", width="small"),
                                "Valor Unitário": st.column_config.NumberColumn(
                                    "Valor Unitário",
                                    help="Valor unitário homologado registrado na ata",
                                    format="R$ %.2f"
                                ),
                                "Qtd Registrada": st.column_config.TextColumn(
                                    "🏛️ 1. Qtd UASG",
                                    help="Quantidade registrada/homologada para a UASG gerenciadora/participante"
                                ),
                                "Qtd Empenhada": st.column_config.TextColumn(
                                    "Qtd Emp. UASG",
                                    help="Quantidade já empenhada pela UASG"
                                ),
                                "Saldo p/ Empenho": st.column_config.TextColumn(
                                    "Saldo UASG",
                                    help="Saldo próprio disponível para empenho pela UASG"
                                ),
                                "Qtd para Adesão": st.column_config.TextColumn(
                                    "🤝 2. Qtd Adesão",
                                    help="Quantidade limite estipulada para adesão (carona na ata)"
                                ),
                                "Saldo para Adesão": st.column_config.TextColumn(
                                    "Saldo Rem. Adesão",
                                    help="Quantidade disponível remanescente para novas adesões de carona"
                                ),
                                "Aceita Adesão": st.column_config.TextColumn(
                                    "Aceita?",
                                    help="Informa se o item aceita adesão/carona"
                                ),
                                "PDF da Ata": st.column_config.LinkColumn(
                                    "Ata Oficial (PNCP)",
                                    display_text="📥 Abrir Ata (PNCP)"
                                )
                            }
                        )

                        st.markdown("---")
                        st.markdown("### 📥 Importar Item Selecionado Diretamente para uma Nota de Crédito")
                        
                        opcoes_import = [
                            f"Item {it['Item']} - {it['Descrição'][:45]}... (Qtd UASG: {it.get('Qtd Registrada', '0')} | Saldo UASG: {it.get('Saldo p/ Empenho', '0')} | Qtd Adesão: {it.get('Qtd para Adesão', '0')} | Saldo Rem. Adesão: {it.get('Saldo para Adesão', '0')})" 
                            for it in itens_pr
                        ]
                        it_escolhido_str = st.selectbox("Selecione o Item para Puxar para a NC:", opcoes_import, key=f"sel_import_{chave_p}")
                        
                        if it_escolhido_str:
                            idx_it_sel = opcoes_import.index(it_escolhido_str)
                            item_alvo = itens_pr[idx_it_sel]

                            ncs_do_ano = [k for k in banco_dados.keys() if k != "CONFIG_REQUISICAO" and extrair_ano(k) == ano_selecionado]
                            ncs_disponiveis = sorted(ncs_do_ano) if ncs_do_ano else sorted([k for k in banco_dados.keys() if k != "CONFIG_REQUISICAO"])
                            
                            if not ncs_disponiveis:
                                st.warning("⚠️ Você ainda não tem nenhuma Nota de Crédito cadastrada. Cadastre uma NC na aba '1. Cadastrar e Lançar Compras' antes de importar itens.")
                            else:
                                idx_nc_ini = 0
                                nc_ativa_ctx = st.session_state.get("vis_item_select_nc", "")
                                if nc_ativa_ctx in ncs_disponiveis:
                                    idx_nc_ini = ncs_disponiveis.index(nc_ativa_ctx)
                                
                                nc_destino = st.selectbox(
                                    "🎯 Selecione a Nota de Crédito (NC) de Destino para este Item:",
                                    ncs_disponiveis,
                                    index=idx_nc_ini,
                                    key=f"sel_nc_dest_{chave_p}_{item_alvo['Item']}"
                                )
                                nd_dest = banco_dados.get(nc_destino, {}).get("nd", "") if nc_destino in banco_dados else ""
                                pi_dest = banco_dados.get(nc_destino, {}).get("pi", "") if nc_destino in banco_dados else ""
                                st.caption(f"📌 **Destino Selecionado:** `{nc_destino}` | **ND:** `{nd_dest or 'Não informada'}` | **PI:** `{pi_dest or 'Não informado'}`")

                                # Exibição de saldos comparativos da UASG e de Adesão
                                c_sal_info1, c_sal_info2 = st.columns(2)
                                with c_sal_info1:
                                    st.info(f"🏛️ **Saldo Próprio da UASG:** `{item_alvo.get('Saldo p/ Empenho', '0')}` (Registrada: `{item_alvo.get('Qtd Registrada', '0')}` | Empenhada: `{item_alvo.get('Qtd Empenhada', '0')}`)")
                                with c_sal_info2:
                                    st.success(f"🤝 **Saldo Remanescente para Adesão:** `{item_alvo.get('Saldo para Adesão', '0')}` (Limite: `{item_alvo.get('Qtd para Adesão', '0')}` | Aceita: **{item_alvo.get('Aceita Adesão', 'Sim')}**)")

                                if item_alvo.get("adesoes_solicitacoes"):
                                    with st.expander(f"📋 Ver Solicitações Aprovadas de Adesão deste Item ({len(item_alvo['adesoes_solicitacoes'])} aprovadas - Total: {item_alvo.get('Adesões Aprovadas', '0')})", expanded=False):
                                        st.dataframe(pd.DataFrame(item_alvo["adesoes_solicitacoes"]), use_container_width=True, hide_index=True)

                                with st.form(f"form_importar_item_{chave_p}_{item_alvo['Item']}_{nc_destino}"):
                                    st.markdown(f"**Item Selecionado:** `{item_alvo['Item']}` - {item_alvo['Descrição']}")
                                    st.markdown(f"• **Fornecedor Identificado:** `{item_alvo['Fornecedor']}`")
                                    st.markdown(f"• **Ata Vinculada:** `{item_alvo['Ata Vinculada']}` | **Pregão:** `{row_p['Nº da Licitação']}`")

                                    tipo_origem_qtd = st.radio(
                                        "Modalidade de Aquisição:",
                                        [
                                            f"Empenho Ordinário da UASG (Saldo Disponível: {item_alvo.get('Saldo p/ Empenho', '0')})",
                                            f"Adesão à Ata / Carona (Saldo Remanescente: {item_alvo.get('Saldo para Adesão', '0')})"
                                        ],
                                        horizontal=True,
                                        key=f"origem_saldo_{chave_p}_{item_alvo['Item']}"
                                    )
                                    is_carona = "Adesão" in tipo_origem_qtd
                                    saldo_base = int(converter_para_float(item_alvo.get("Saldo para Adesão" if is_carona else "Saldo p/ Empenho", "0")))

                                    c_imp1, c_imp2, c_imp3 = st.columns(3)
                                    with c_imp1:
                                        st.text_input("NC de Destino (Confirmada):", value=nc_destino, disabled=True)
                                    with c_imp2:
                                        if saldo_base <= 0:
                                            st.caption(f"⚠️ Atenção: Saldo {'de adesão' if is_carona else 'da UASG'} zerado.")
                                            qtd_para_importar = st.number_input("Quantidade a Empenhar / Comprar:", min_value=0, value=0, step=1)
                                        else:
                                            qtd_para_importar = st.number_input("Quantidade a Empenhar / Comprar:", min_value=1, value=saldo_base, step=1)
                                    with c_imp3:
                                        v_sug = float(item_alvo.get("Valor Unitario Sugerido", 0.0))
                                        valor_unit_imp = st.number_input("Valor Unitário (R$):", min_value=0.0, value=v_sug, step=0.01)

                                    sugestao_ia_imp = _cache_classificacao_ia.get(f"{nd_dest}_{item_alvo.get('Descrição', '').strip().lower()}")
                                    opcoes_sub_imp, idx_sub_imp, mapa_sub_imp = montar_opcoes_subitem(
                                        nd_dest, 
                                        item_alvo.get("Descrição", ""),
                                        sugestao_ia=sugestao_ia_imp
                                    )

                                    c_imp4, c_imp5, c_imp6 = st.columns(3)
                                    with c_imp4:
                                        sub_sel_imp = st.selectbox(
                                            "Sub Item Correspondente (da Função da ND):",
                                            opcoes_sub_imp,
                                            index=idx_sub_imp,
                                            help=f"Correspondências identificadas na FUNÇÃO oficial do SIAFI da ND {nd_dest}. Você pode escolher qualquer opção da lista.",
                                            key=f"sel_sub_imp_{chave_p}_{item_alvo['Item']}"
                                        )
                                        if sub_sel_imp == "✏️ Digitar outro código manualmente...":
                                            subitem_imp_final = st.text_input("Código do Subitem (2 dígitos):", max_chars=2, key=f"sub_man_{chave_p}_{item_alvo['Item']}").strip()
                                        else:
                                            subitem_imp_final = mapa_sub_imp.get(sub_sel_imp, extrair_codigo_subitem(sub_sel_imp))
                                    with c_imp5:
                                        sit_imp = st.selectbox("Situação Inicial:", ["Planejamento", "Aguardando entrega", "Recebido"])
                                    with c_imp6:
                                        pdf_link = item_alvo.get("PDF da Ata")
                                        if pdf_link:
                                            st.markdown(f"[📥 Visualizar Ata Original (PDF)]({pdf_link})")

                                    func_imp_txt = obter_funcao_subitem(nd_dest, subitem_imp_final)
                                    if func_imp_txt:
                                        st.caption(f"📖 **Função do Subitem {subitem_imp_final}:** {func_imp_txt}")

                                    btn_confirmar_import = st.form_submit_button("🚀 Confirmar Importação deste Item para a NC", type="primary", use_container_width=True)

                                    if btn_confirmar_import:
                                        if tipo_perfil == "Fiscal":
                                            st.error("O perfil de Fiscal não possui permissão para incluir itens.")
                                        else:
                                            cnpj_puro = item_alvo.get("CNPJ Puro", "")
                                            forn_puro = item_alvo.get("Fornecedor Puro", "")
                                            
                                            if cnpj_puro and (not forn_puro or forn_puro == cnpj_puro or len(re.findall(r"[A-Za-zÀ-ÿ]{3,}", forn_puro)) == 0):
                                                nome_rec = consultar_razao_social_cnpj(cnpj_puro)
                                                if nome_rec:
                                                    forn_puro = nome_rec
                                            
                                            if not forn_puro:
                                                forn_puro = item_alvo.get("Fornecedor", "NÃO INFORMADO")

                                            sub_final_imp = subitem_imp_final if subitem_imp_final else determinar_subitem(nd_dest, item_alvo.get("Descrição", ""))

                                            novo_item_nc = {
                                                "_uid": f"it_{nc_destino}_{int(time.time())}_{uuid.uuid4().hex[:6]}",
                                                "Item": int(item_alvo["Item"]) if str(item_alvo["Item"]).isdigit() else 1,
                                                "Subitem": sub_final_imp,
                                                "Nome": item_alvo["Descrição"].strip(),
                                                "Valor Unitário": float(valor_unit_imp),
                                                "Qtd": int(qtd_para_importar),
                                                "Total": float(valor_unit_imp * qtd_para_importar),
                                                "UASG": str(row_p["UASG"]),
                                                "Pregão": str(row_p["Nº da Licitação"]),
                                                "Ata": str(item_alvo["Ata Vinculada"]),
                                                "Fornecedor": forn_puro.strip().upper(),
                                                "CNPJ": formatar_cnpj(cnpj_puro),
                                                "Situação": sit_imp
                                            }

                                            if nc_destino not in banco_dados:
                                                st.error("Nota de Crédito não encontrada.")
                                            else:
                                                if "itens" not in banco_dados[nc_destino]:
                                                    banco_dados[nc_destino]["itens"] = []
                                                banco_dados[nc_destino]["itens"].append(novo_item_nc)
                                                salvar_dados(banco_dados)
                                                st.session_state.banco = banco_dados
                                                st.session_state["vis_item_select_nc"] = nc_destino
                                                st.success(f"🎉 Item nº {item_alvo['Item']} importado com sucesso para a NC **{nc_destino}** com valor de R$ {valor_unit_imp:,.2f}!")
                                                st.toast(f"Item {item_alvo['Item']} adicionado à NC {nc_destino}!")
                                                st.rerun()
                    else:
                        st.warning("Nenhum item localizado no pregão.")

# =====================================================================
# ABA 5: GERENCIAR ACESSOS E EQUIPE
# =====================================================================
with tab_acessos:
    if tipo_perfil == "Operador":
        st.warning("⚠️ **Acesso Restrito:** O seu perfil de Operador não tem permissão para gerenciar usuários ou transferir perfis.")
    else:
        st.subheader("👥 Gestão de Acessos, Equipe e Transferência de Funções")
        
        # Recupera usuários do Supabase de acordo com a hierarquia
        membros_raw = []
        try:
            if supabase:
                if tipo_perfil == "Chefe":
                    st.info(f"👑 **Painel do Chefe de Seção ({secao_user}):** Você visualiza os integrantes da sua seção, pode cadastrar novos Operadores e transferir a Chefia da Seção.")
                    resp_membros = supabase.table("usuarios").select("id, nome, perfil, secao, om").eq("om", om_user).eq("secao", secao_user).execute()
                else:
                    st.info(f"🛡️ **Painel do Fiscal da OM ({om_user}):** Você tem visão corporativa completa de todas as seções, pode cadastrar Chefes/Operadores e transferir a função de Fiscal Administrativo.")
                    resp_membros = supabase.table("usuarios").select("id, nome, perfil, secao, om").eq("om", om_user).execute()
                membros_raw = resp_membros.data if resp_membros and resp_membros.data else []
        except Exception as e:
            st.error(formatar_erro_supabase(e, "consulta de militares da OM"))
            membros_raw = []
        
        # Abas internas para organização exemplar
        aba_equipe_vis, aba_transferir, aba_cadastrar_user = st.tabs([
            "📋 Integrantes Cadastrados",
            "🔄 Transferência de Perfil / Função",
            "➕ Cadastrar Novo Militar"
        ])
        
        # -------------------------------------------------------------
        # 1. INTEGRANTES CADASTRADOS (VISUALIZAÇÃO DE SUBORDINADOS)
        # -------------------------------------------------------------
        with aba_equipe_vis:
            st.markdown("#### 📋 Militares Cadastrados na sua Esfera de Gestão")
            
            if tipo_perfil == "Fiscal":
                secoes_encontradas = sorted(list(set([m["secao"] for m in membros_raw if m.get("secao")])))
                col_f_sec, col_f_busca = st.columns([1, 2])
                with col_f_sec:
                    filtro_sec_view = st.selectbox("Filtrar por Seção:", ["Todas as Seções"] + secoes_encontradas)
                with col_f_busca:
                    termo_busca_user = st.text_input("Buscar por Nome ou Login:", placeholder="Digite para filtrar...").strip().lower()
                
                membros_filtrados = [
                    m for m in membros_raw 
                    if (filtro_sec_view == "Todas as Seções" or m.get("secao") == filtro_sec_view)
                    and (not termo_busca_user or termo_busca_user in (m.get("nome") or "").lower() or termo_busca_user in (m.get("id") or "").lower())
                ]
            else:
                termo_busca_user = st.text_input("Buscar militar na seção:", placeholder="Digite o nome ou login...").strip().lower()
                membros_filtrados = [
                    m for m in membros_raw 
                    if not termo_busca_user or termo_busca_user in (m.get("nome") or "").lower() or termo_busca_user in (m.get("id") or "").lower()
                ]
            
            # Métricas da equipe
            total_integrantes = len(membros_filtrados)
            qtd_chefes = len([m for m in membros_filtrados if m.get("perfil") == "Chefe"])
            qtd_operadores = len([m for m in membros_filtrados if m.get("perfil") == "Operador"])
            qtd_fiscais = len([m for m in membros_filtrados if m.get("perfil") == "Fiscal"])
            
            m_c1, m_c2, m_c3, m_c4 = st.columns(4)
            with m_c1:
                st.metric("Total de Integrantes", total_integrantes)
            with m_c2:
                st.metric("Chefes de Seção", qtd_chefes)
            with m_c3:
                st.metric("Operadores", qtd_operadores)
            with m_c4:
                st.metric("Fiscais", qtd_fiscais)
                
            st.write("")
            
            if membros_filtrados:
                dados_tabela_equipe = []
                for m in membros_filtrados:
                    eh_voce = " (Você)" if m["id"] == usuario_atual else ""
                    dados_tabela_equipe.append({
                        "Login / ID": m.get("id"),
                        "Nome / Posto": m.get("nome"),
                        "Perfil": m.get("perfil"),
                        "Seção": m.get("secao"),
                        "Situação": f"Ativo{eh_voce}"
                    })
                df_equipe = pd.DataFrame(dados_tabela_equipe)
                st.dataframe(df_equipe, use_container_width=True, hide_index=True)
            else:
                st.info("Nenhum militar localizado com os filtros informados.")

            st.write("")
            st.markdown("##### 🗑️ Excluir Operador")
            if tipo_perfil == "Chefe":
                ops_disponiveis_del = [m for m in membros_raw if m.get("secao") == secao_user and m.get("perfil") == "Operador" and m.get("id") != usuario_atual]
            else:
                ops_disponiveis_del = [m for m in membros_raw if m.get("perfil") == "Operador" and m.get("id") != usuario_atual]

            if not ops_disponiveis_del:
                st.caption("ℹ️ Nenhum operador disponível para exclusão nesta seção/OM.")
            else:
                with st.expander("🗑️ Excluir Operador do Sistema", expanded=False):
                    st.caption("Remova permanentemente o acesso de um Operador à sua seção/OM.")
                    mapa_del = {
                        f"{op.get('nome')} (login: {op.get('id')}) — Seção: {op.get('secao')}": op 
                        for op in ops_disponiveis_del
                    }
                    sel_del_label = st.selectbox("Selecione o Operador para remover:", list(mapa_del.keys()), key="sel_op_para_excluir")
                    op_del_obj = mapa_del[sel_del_label]
                    
                    st.warning(f"Atenção: O operador **{op_del_obj.get('nome')}** (login: `{op_del_obj.get('id')}`) perderá totalmente o acesso ao sistema.")
                    conf_del = st.checkbox(
                        f"Declaro que confirmo a exclusão definitiva do operador {op_del_obj.get('nome')}.", 
                        key=f"chk_del_{op_del_obj.get('id')}"
                    )
                    
                    if st.button("🗑️ Excluir Operador Definitivamente", type="secondary", key=f"btn_del_{op_del_obj.get('id')}"):
                        if not conf_del:
                            st.error("Marque a caixa de confirmação para autorizar a exclusão.")
                        else:
                            try:
                                supabase.table("usuarios").delete().eq("id", op_del_obj["id"]).execute()
                                st.success(f"Operador **{op_del_obj.get('nome')}** excluído com sucesso!")
                                st.toast("Operador excluído com sucesso!")
                                st.rerun()
                            except Exception as e_del:
                                st.error(f"Erro ao excluir operador: {e_del}")

        # -------------------------------------------------------------
        # 2. TRANSFERÊNCIA DE PERFIL / FUNÇÃO (PASSAGEM DE COMANDO/CHEFIA)
        # -------------------------------------------------------------
        with aba_transferir:
            st.markdown("#### 🔄 Passagem e Transferência de Função")
            
            if tipo_perfil == "Chefe":
                st.markdown(f"""
                Você está conectado como **Chefe da Seção {secao_user}**.  
                Neste painel, você pode transferir a Chefia da Seção para um dos **Operadores** cadastrados na sua seção.  
                **Atenção às regras:**
                - O Operador selecionado será promovido a **Chefe** da Seção **{secao_user}**.
                - O seu usuário atual (`{usuario_atual}`) continuará acessando normalmente o sistema, mas passará a ter o perfil de **Operador**.
                """)
                
                operadores_secao = [
                    m for m in membros_raw 
                    if m.get("secao") == secao_user and m.get("perfil") == "Operador" and m.get("id") != usuario_atual
                ]
                
                if not operadores_secao:
                    st.warning(f"⚠️ Não há nenhum **Operador** cadastrado na seção **{secao_user}** para o qual transferir a chefia. Cadastre um operador na aba 'Cadastrar Novo Militar' antes de realizar a transferência.")
                else:
                    mapa_op_chefe = {
                        f"{op['nome']} (login: {op['id']})": op
                        for op in operadores_secao
                    }
                    
                    op_sel_label = st.selectbox(
                        "Selecione o militar para assumir a Chefia da Seção:",
                        list(mapa_op_chefe.keys()),
                        key="sel_transf_chefe_box"
                    )
                    candidato_chefe = mapa_op_chefe[op_sel_label]
                    
                    st.info(f"O militar **{candidato_chefe['nome']}** passará a ser o novo Chefe da Seção {secao_user}.")
                    confirma_chefe = st.checkbox(
                        f"Declaro que estou ciente da passagem da Chefia para {candidato_chefe['nome']} e que meu perfil passará a ser Operador.",
                        key=f"chk_transf_chefe_{candidato_chefe['id']}"
                    )
                    
                    btn_transf_chefe = st.button("🔄 Confirmar Transferência de Chefia", type="primary", use_container_width=True, key="btn_transf_chefia_act")
                    if btn_transf_chefe:
                        if not confirma_chefe:
                            st.error("Você deve marcar a caixa de confirmação para efetivar a transferência.")
                        else:
                            try:
                                # Promove o operador a Chefe
                                supabase.table("usuarios").update({"perfil": "Chefe"}).eq("id", candidato_chefe["id"]).execute()
                                # Atualiza o perfil do chefe atual para Operador
                                supabase.table("usuarios").update({"perfil": "Operador"}).eq("id", usuario_atual).execute()
                                
                                st.success(f"🎉 Chefia da Seção {secao_user} transferida com sucesso para {candidato_chefe['nome']}! Seu perfil foi alterado para Operador.")
                                st.toast("Transferência concluída com sucesso!")
                                st.rerun()
                            except Exception as e_transf:
                                st.error(f"Erro ao processar transferência: {e_transf}")
            
            elif tipo_perfil == "Fiscal":
                st.markdown(f"""
                Você está conectado como **Fiscal Administrativo Geral do {om_user}**.  
                Neste painel, você pode transferir a função de Fiscal da OM para qualquer outro militar cadastrado na OM (seja ele Chefe ou Operador de qualquer seção).  
                **Atenção às regras:**
                - O militar selecionado assumirá o perfil de **Fiscal** geral da OM **{om_user}**.
                - O seu perfil atual passará a ser **Chefe** da sua seção (`{secao_user}`).
                """)
                
                outros_militares_om = [
                    m for m in membros_raw 
                    if m.get("id") != usuario_atual
                ]
                
                if not outros_militares_om:
                    st.warning(f"⚠️ Não há outros militares cadastrados no **{om_user}**. Cadastre novos militares antes de transferir a função de Fiscal.")
                else:
                    mapa_mil_fiscal = {
                        f"{m['nome']} — Seção: {m['secao']} (Perfil atual: {m['perfil']}) [login: {m['id']}]": m
                        for m in outros_militares_om
                    }
                    
                    m_sel_label = st.selectbox(
                        "Selecione o militar para assumir a função de Fiscal da OM:",
                        list(mapa_mil_fiscal.keys()),
                        key="sel_transf_fiscal_box"
                    )
                    candidato_fiscal = mapa_mil_fiscal[m_sel_label]
                    
                    perfil_destino_antigo = st.selectbox(
                        "Definir o seu novo perfil após a transferência:",
                        ["Chefe", "Operador"],
                        help="Qual perfil você passará a ter na sua seção.",
                        key="sel_perfil_antigo_fiscal_box"
                    )
                    
                    st.info(f"O militar **{candidato_fiscal['nome']}** ({candidato_fiscal['secao']}) passará a ser o novo Fiscal da OM. Seu perfil será alterado para **{perfil_destino_antigo}** da seção {secao_user}.")
                    confirma_fiscal = st.checkbox(
                        f"Declaro que estou ciente da transferência da função de Fiscal da OM para {candidato_fiscal['nome']}.",
                        key=f"chk_transf_fisc_{candidato_fiscal['id']}"
                    )
                    
                    btn_transf_fiscal = st.button("🔄 Confirmar Transferência de Fiscal da OM", type="primary", use_container_width=True, key="btn_transf_fiscal_act")
                    if btn_transf_fiscal:
                        if not confirma_fiscal:
                            st.error("Você deve marcar a caixa de confirmação para efetivar a transferência.")
                        else:
                            try:
                                # Promove o militar selecionado a Fiscal
                                supabase.table("usuarios").update({"perfil": "Fiscal"}).eq("id", candidato_fiscal["id"]).execute()
                                # Atualiza o fiscal atual para Chefe ou Operador
                                supabase.table("usuarios").update({"perfil": perfil_destino_antigo}).eq("id", usuario_atual).execute()
                                
                                st.success(f"🎉 Função de Fiscal da OM transferida com sucesso para {candidato_fiscal['nome']}! Seu perfil foi atualizado para {perfil_destino_antigo}.")
                                st.toast("Transferência de Fiscal concluída com sucesso!")
                                st.rerun()
                            except Exception as e_fisc:
                                st.error(f"Erro ao processar transferência de Fiscal: {e_fisc}")


        # -------------------------------------------------------------
        # 3. CADASTRAR NOVO MILITAR NA EQUIPE
        # -------------------------------------------------------------
        with aba_cadastrar_user:
            st.markdown("#### ➕ Cadastro de Novo Integrante")
            if tipo_perfil == "Chefe":
                st.info(f"Como **Chefe**, você cadastra novos **Operadores** diretamente para a seção **{secao_user}**.")
                opcoes_perfil_novo = ["Operador"]
                secoes_permitidas = [secao_user]
            else:
                st.info(f"Como **Fiscal**, você pode cadastrar **Chefes** e **Operadores** para qualquer seção do **{om_user}**.")
                opcoes_perfil_novo = ["Chefe", "Operador"]
                
                secoes_permitidas = [secao_user]
                try:
                    if supabase:
                        resp_secoes_gerais = supabase.table("usuarios").select("secao").eq("om", om_user).execute()
                        if resp_secoes_gerais and resp_secoes_gerais.data:
                            secoes_permitidas = sorted(list(set([r["secao"] for r in resp_secoes_gerais.data if r.get("secao")])))
                except Exception:
                    pass
                if not secoes_permitidas:
                    secoes_permitidas = [secao_user]
                secoes_permitidas.append("NOVA SEÇÃO...")
                
            with st.form("form_novo_usuario_interno"):
                col_add1, col_add2 = st.columns(2)
                with col_add1:
                    novo_int_user = st.text_input("Usuário de Login:").strip().lower()
                    novo_int_nome = st.text_input("Nome/Posto (Ex: Cb Silva):")
                with col_add2:
                    novo_int_senha = st.text_input("Definir Senha Temporária:", type="password")
                    novo_int_perfil = st.selectbox("Nível de Acesso:", opcoes_perfil_novo)
                    
                if tipo_perfil == "Fiscal":
                    secao_selecionada = st.selectbox("Vincular à Seção:", secoes_permitidas)
                    if secao_selecionada == "NOVA SEÇÃO...":
                        secao_final = st.text_input("Digite o nome da Nova Seção (Ex: ALMOX):").strip().upper()
                    else:
                        secao_final = secao_selecionada
                else:
                    secao_final = secao_user
                    
                if st.form_submit_button("Cadastrar Novo Militar", type="primary", use_container_width=True):
                    if not novo_int_user or not novo_int_senha or not novo_int_nome or not secao_final:
                        st.warning("Preencha todos os campos para cadastrar o militar.")
                    elif not supabase:
                        st.error("Serviço de banco de dados não está conectado.")
                    else:
                        try:
                            verifica_existencia = supabase.table("usuarios").select("id").eq("id", novo_int_user).execute()
                            if verifica_existencia.data and len(verifica_existencia.data) > 0:
                                st.error("Este usuário já existe no sistema.")
                            else:
                                supabase.table("usuarios").insert({
                                    "id": novo_int_user, 
                                    "senha": hash_senha(novo_int_senha), 
                                    "nome": novo_int_nome, 
                                    "om": om_user, 
                                    "secao": secao_final, 
                                    "perfil": novo_int_perfil
                                }).execute()
                                
                                id_cofre = f"{om_user}_{secao_final}"
                                verifica_cofre = supabase.table("dados").select("id").eq("id", id_cofre).execute()
                                if not verifica_cofre.data or len(verifica_cofre.data) == 0:
                                    supabase.table("dados").insert({"id": id_cofre, "ncs": {}}).execute()
                                
                                st.success(f"✅ Conta criada com senha criptografada para {novo_int_nome} na Seção {secao_final}!")
                                st.toast("Militar cadastrado com sucesso!")
                                st.rerun()
                        except Exception as e_reg:
                            st.error(formatar_erro_supabase(e_reg, "cadastro de novo integrante"))
