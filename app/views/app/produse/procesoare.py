from django.db.models import Sum
from django.shortcuts import render

from app.models import Procesor
from app.utils.produse import COLOANE_SORTARE_PROCESOR, ProcesorFilterForm, proceseaza_detaliu_produs, proceseaza_listare_produse, prefetch_promotii_active

def handler(request):
    context = proceseaza_listare_produse(
        request,
        Procesor.objects.all(),
        COLOANE_SORTARE_PROCESOR,
        ProcesorFilterForm,
    )
    context.update({
        'titlu_pagina': 'Procesoare',
        'subtitlu_pagina': 'Procesoare multi-core de ultimă generație pentru desktopuri performante.',
        'categorie': None,
    })
    return render(request, 'app/produse/lista_produse.html', context)


def detaliu(request, slug):
    produs = (
        Procesor.objects.select_related('brand')
        .prefetch_related('categorii', prefetch_promotii_active())
        .annotate(stoc_total=Sum('stocuri__cantitate', default=0))
        .filter(slug=slug)
        .first()
    )
    if produs is None:
        return render(
            request,
            'app/eroare.html',
            {
                'titlu_eroare': 'Procesorul nu a fost găsit',
                'mesaj_eroare': f'Nu există niciun procesor cu identificatorul "{slug}".',
                'cod_eroare': 404,
            },
            status=404,
        )
    
    return render(
        request,
        'app/produse/detaliu_produs.html',
        proceseaza_detaliu_produs(produs),
    )
