from django.http import HttpRequest

COLOANE_SORTARE_COMUNE = [
    ('nume', 'Nume'),
    ('pret', 'Preț'),
    ('data_lansare', 'Dată lansare'),
    ('stoc', 'Stoc'),
]

COLOANE_SORTARE_LAPTOP = COLOANE_SORTARE_COMUNE + [
    ('capacitate_ram', 'Memorie RAM'),
    ('capacitate_stocare', 'Stocare'),
    ('dimensiune_ecran', 'Dimensiune ecran'),
]

COLOANE_SORTARE_PLACA_VIDEO = COLOANE_SORTARE_COMUNE + [
    ('memorie', 'Memorie VRAM'),
    ('frecventa', 'Frecvență'),
]

COLOANE_SORTARE_PROCESOR = COLOANE_SORTARE_COMUNE + [
    ('numar_nuclee', 'Număr nuclee'),
    ('frecventa', 'Frecvență'),
]

def parseaza_sortare_produse(request:HttpRequest,coloane_sortare:list[tuple[str,str]]):
    allowed_cols = {col_key for col_key, _ in coloane_sortare}
    current_col = request.GET.get('col', '').strip()
    current_sort = request.GET.get('sort', '').strip().lower()
    
    if current_col not in allowed_cols:
        current_col = 'data_lansare'
    if current_sort not in ('a', 'd'):
        current_sort = 'a'
        
    return current_col, current_sort