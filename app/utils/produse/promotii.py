from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db.models import (
    Case,
    DecimalField,
    ExpressionWrapper,
    F,
    OuterRef,
    Prefetch,
    QuerySet,
    Subquery,
    Value,
    When,
)
from django.db.models.functions import Coalesce, Greatest, Round, Now
from .afisare_produse import formateaza_label_discount
from app.models import Promotie, Produs

ZERO_DEC = Decimal("0.00")
DOUA_ZECIMALE = Decimal("0.00")
SUTA_DEC = Decimal("100.00")

output_field_pret = DecimalField(max_digits=10, decimal_places=2)


def obtine_promotii_active_queryset() -> QuerySet[Promotie]:
    return Promotie.objects.filter(data_inceput__lte=Now(), data_sfarsit__gte=Now())


def prefetch_promotii_active() -> Prefetch:
    return Prefetch(
            "promotii",
            queryset=(obtine_promotii_active_queryset()),
            to_attr="promotii_active"
       )
    

def cu_pret_efectiv(queryset: QuerySet) -> QuerySet:    
    # Folosim subquery pentru calcularea pretului efectiv in cazul in care
    # utilizatorul sorteaza dupa pret, deoarece nu putem pagina rezultatele 
    # folosind promotii active.
    economie_bruta = Case(
      When(
          tip_discount=Promotie.TipDiscount.PROCENT,
          then=Round(
              ExpressionWrapper(
                  OuterRef("pret") * F("discount") / Value(SUTA_DEC),
                  output_field=output_field_pret,
              ),
              precision=2,
          ),
      ),
      When(
          tip_discount=Promotie.TipDiscount.SUMA,
          then=ExpressionWrapper(F("discount"), output_field=output_field_pret),
      ),
      default=Value(ZERO_DEC),
      output_field=output_field_pret,
    )
    
    economie_sub_query = Subquery(
            obtine_promotii_active_queryset()
            .filter(produse=OuterRef("pk"))
            .annotate(economie_calculata=economie_bruta)
            .order_by("-economie_calculata", "data_sfarsit", "pk")
            .values("economie_calculata")[:1],
            output_field=output_field_pret,
    )
    
    economie_efectiva = Coalesce(
        economie_sub_query,
        Value(ZERO_DEC),
        output_field=output_field_pret,
    )

    return queryset.annotate(
        pret_efectiv=Greatest(
            ExpressionWrapper(F("pret") - economie_efectiva, output_field=output_field_pret),
            Value(ZERO_DEC),
            output_field=output_field_pret,
        )
    )

def cu_promotii_si_pret_efectiv(queryset: QuerySet) -> QuerySet:
    return cu_pret_efectiv(queryset).prefetch_related(prefetch_promotii_active())

def calculeaza_economie_promotie(pret: Decimal, promotie: Promotie) -> Decimal:
    if pret <= ZERO_DEC:
        return ZERO_DEC

    if promotie.tip_discount == Promotie.TipDiscount.PROCENT:
        economie = (pret * Decimal(promotie.discount) / SUTA_DEC).quantize(
            DOUA_ZECIMALE,
            rounding=ROUND_HALF_UP,
        )
    elif promotie.tip_discount == Promotie.TipDiscount.SUMA:
        economie = Decimal(promotie.discount).quantize(
            DOUA_ZECIMALE,
            rounding=ROUND_HALF_UP,
        )
    else:
        return ZERO_DEC

    if economie <= ZERO_DEC:
        return ZERO_DEC

    return min(pret, economie)

def selecteaza_cea_mai_buna_promotie(
    produs: Produs,
    promotii_active: list[Promotie],
) -> dict[str, Any] | None:
    pret_vechi = produs.pret
    candidate: list[tuple[Decimal, Promotie]] = []

    for promotie in promotii_active:
        economie = calculeaza_economie_promotie(pret_vechi, promotie)
        if economie > ZERO_DEC:
            candidate.append((economie, promotie))

    if len(candidate) == 0:
        return None

    # Best Discount Wins: cea mai mare economie in RON, apoi promotia care expira mai repede, apoi id-ul cel mai mic.
    best_economie, best_promotie = min(
        candidate,
        key=lambda item: (-item[0], item[1].data_sfarsit, item[1].pk),
    )
    pret_nou = max(ZERO_DEC, (pret_vechi - best_economie).quantize(DOUA_ZECIMALE, rounding=ROUND_HALF_UP))

    return {
        'promotie': best_promotie,
        'tip_discount': best_promotie.tip_discount,
        'label_discount': formateaza_label_discount(best_promotie, best_economie),
        'pret_vechi': pret_vechi,
        'pret_nou': pret_nou,
        'economie': best_economie,
        'numar_promotii_active': len(candidate),
    }


def ataseaza_cea_mai_buna_promotie(produse: list[Produs]) -> list[Produs]:
    if not produse:
        return []
    for produs in produse:
        promotii_active = getattr(produs, "promotii_active", None)
        if promotii_active is None:
            promotii_active = list(produs.promotii.filter(data_sfarsit__gte=Now(),data_inceput__lte=Now()))  # type: ignore
        produs.info_promotie = selecteaza_cea_mai_buna_promotie(produs, promotii_active) # type: ignore
    return produse


def obtine_pret_efectiv(produs: Any) -> Decimal:
    pret_efectiv = getattr(produs, "pret_efectiv", None)
    if pret_efectiv is not None:
        return pret_efectiv
    info_promotie = getattr(produs, 'info_promotie', None)
    if info_promotie is not None:
        return info_promotie['pret_nou']
    return produs.pret
