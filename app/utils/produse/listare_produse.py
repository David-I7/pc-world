from typing import Any
from urllib.parse import urlencode
from pc_world.settings import PROD_PER_PAG, PRODUSE_DISPLAY_K, PRODUSE_SIMILARE_K, STOC_MIN
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Sum
from django.http import HttpRequest

from .afisare_produse import formateaza_garantie
from .sort import parseaza_sortare_produse
from .promotii import (
    ataseaza_cea_mai_buna_promotie,
    obtine_promotii_active_queryset,
    prefetch_promotii_active,
    cu_pret_efectiv
)
from .specificatii import genereaza_specificatii_cheie, genereaza_specificatii_detaliate
from app.models import Categorie, Produs

def construieste_url_query(base_path, col='', sort_dir='', tags=None, page=None):
    params = []
    if col:
        params.append(('col', col))
    if sort_dir:
        params.append(('sort', sort_dir))
    if tags:
        for tag in tags:
            params.append(('tag', tag))
    if page is not None:
        params.append(('page', str(page)))
    if not params:
        return base_path
    return f"{base_path}?{urlencode(params)}"


def pagineaza_produse(request: HttpRequest, qs, current_col:str, current_sort:str, active_tags):
    order_map = {
        'pret': 'pret_efectiv',
        'stoc': 'stoc_total',
    }
    order_field = order_map.get(current_col, current_col)
    
    if current_col == 'pret':
        qs = cu_pret_efectiv(qs)

    if current_sort == 'd':
        qs = qs.order_by(f'-{order_field}', 'id')
    else:
        current_sort = 'a'
        qs = qs.order_by(order_field, 'id')

    per_page = PROD_PER_PAG
    page = request.GET.get('page', 1)
    paginator = Paginator(qs, per_page)
    page_obj = paginator.get_page(page)
    produse: list[Produs] = ataseaza_cea_mai_buna_promotie(list(page_obj.object_list))
      
    base_path = request.path  
    url_pagina_anterioara = (
            construieste_url_query(
                base_path,
                col=current_col,
                sort_dir=current_sort,
                tags=active_tags,
                page=page_obj.previous_page_number(),
            )
            if page_obj.has_previous()
            else None
        )
    url_pagina_urmatoare = (
          construieste_url_query(
              base_path,
              col=current_col,
              sort_dir=current_sort,
              tags=active_tags,
              page=page_obj.next_page_number(),
          )
          if page_obj.has_next()
          else None
      )
      
    return {
      'total': page_obj.paginator.count,
      'produse': produse,
      'start_index': page_obj.start_index(),
      'end_index': page_obj.end_index(),
      'pagina_curenta': page_obj.number,
      'numar_total_pagini': page_obj.paginator.num_pages,
      'url_pagina_anterioara': url_pagina_anterioara,
      'url_pagina_urmatoare': url_pagina_urmatoare,
    }
  

def proceseaza_listare_produse(request:HttpRequest, queryset_produse, coloane_sortare):
    qs = (
        queryset_produse.select_related('brand')
        .prefetch_related('categorii',prefetch_promotii_active())
        .annotate(stoc_total=Sum('stocuri__cantitate', default=0))
    )

    active_tags = []
    for tag in request.GET.getlist('tag'):
        if tag not in active_tags:
            active_tags.append(tag)

    if active_tags:
        qs = qs.filter(taguri__contains=active_tags)

    current_col, current_sort = parseaza_sortare_produse(request,coloane_sortare)

    paginare = pagineaza_produse(request, qs, current_col, current_sort, active_tags)
    produse_list: list[Produs] = paginare['produse']
    
    base_path = request.path
    for produs in produse_list:
        produs.listare = "DETALIATA" #type: ignore
        produs.specificatii_scurte = genereaza_specificatii_cheie(produs) # type: ignore
        produs.taguri_linkuri = [] # type: ignore
        for tag in produs.taguri or []:
            next_tags = active_tags if tag in active_tags else active_tags + [tag]
            produs.taguri_linkuri.append({ #type: ignore
                'nume': tag,
                'activ': tag in active_tags,
                'url': construieste_url_query(
                    base_path,
                    col=current_col,
                    sort_dir=current_sort,
                    tags=next_tags,
                ),
            })

    active_tags_links = [
        {
            'nume': tag,
            'url_elimina': construieste_url_query(
                base_path,
                col=current_col,
                sort_dir=current_sort,
                tags=[t for t in active_tags if t != tag],
            ),
        }
        for tag in active_tags
    ]
    url_reset_sortare = construieste_url_query(base_path, tags=active_tags)

    context = {
        'produse_paginate': paginare,
        'active_tags': active_tags,
        'active_tags_links': active_tags_links,
        'current_col': current_col,
        'current_sort': current_sort,
        'coloane_sortare': coloane_sortare,
        'url_reset_sortare': url_reset_sortare,
        'stoc_min': STOC_MIN,
    }
    return context
 

def obtine_produse_similare(produs, k=None):
    if k is None:
        k = PRODUSE_SIMILARE_K

    categorii_ids = list(produs.categorii.values_list('id', flat=True))
    if not categorii_ids:
        return []

    are_categorie_comuna = Categorie.objects.filter(
        id__in=categorii_ids,
        produse=OuterRef('pk'),
    )
    produse: list[Any] = list(
        Produs.objects.filter(Exists(are_categorie_comuna))
        .exclude(pk=produs.pk)
        .select_related('brand')
        .prefetch_related(prefetch_promotii_active())
        .annotate(stoc_total=Sum('stocuri__cantitate', default=0))
        .order_by('?')[:k]
    )

    ataseaza_cea_mai_buna_promotie(produse)
    for p in produse:
        p.listare = "COMPACTA"

    return produse


def obtine_produse_display(tip_produs: Produs.TipProdus, k=None):
    if k is None:
        k = PRODUSE_DISPLAY_K

    produse_cu_promotii: list[Produs] = list(
        Produs.objects.filter(tip_produs=tip_produs)
        .select_related('brand')
        .prefetch_related(prefetch_promotii_active())
        .annotate(stoc_total=Sum('stocuri__cantitate', default=0))
        .order_by('?')[:k]
    )

    ataseaza_cea_mai_buna_promotie(produse_cu_promotii)
    for p in produse_cu_promotii:
        p.listare = "COMPACTA" # type: ignore

    return produse_cu_promotii


def obtine_produse_promotii(k=None):
    if k is None:
        k = PRODUSE_DISPLAY_K

    are_promotie_activa = obtine_promotii_active_queryset().filter(
        produse=OuterRef('pk'),
        discount__gt=0,
    )
    produse = list(
        Produs.objects.filter(Exists(are_promotie_activa))
        .select_related('brand')
        .prefetch_related(prefetch_promotii_active())
        .annotate(stoc_total=Sum('stocuri__cantitate', default=0))
        .order_by('?')[:k]
    )

    ataseaza_cea_mai_buna_promotie(produse)
    for p in produse:
        p.listare = "COMPACTA" #type: ignore

    return produse


def proceseaza_detaliu_produs(produs):
    ataseaza_cea_mai_buna_promotie([produs])
    return {
        'produs': produs,
        'specificatii': genereaza_specificatii_detaliate(produs),
        'garantie_formatata': formateaza_garantie(produs.durata_garantie),
        'produse_similare': obtine_produse_similare(produs),
        'stoc_min': STOC_MIN,
    }
