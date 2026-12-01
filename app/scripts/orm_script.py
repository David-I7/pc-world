from pprint import pprint
from decimal import Decimal

from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Sum, OuterRef, Avg, Min, Max, Count, Prefetch, Exists, Value, Subquery, Window, F, Case, When, ExpressionWrapper, DecimalField
from django.db.models.functions import Round, Now, Coalesce,Rank, Greatest, Least
from django.forms.models import model_to_dict

from ..models import Produs, Brand, Laptop, Promotie, Stoc


def run():
  output_field_pret = DecimalField(max_digits=10, decimal_places=2)
  ZERO_DEC = Decimal("0.00")
  SUTA_DEC = Decimal("100.00")
  economie_bruta = Case(
          When(
              tip_discount=Promotie.TipDiscount.PROCENT,
              then=Round(
                  ExpressionWrapper(
                      F("produse__pret") * F("discount") / Value(SUTA_DEC),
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
  
  produse = Produs.objects.prefetch_related(
      Prefetch(
          "promotii",
          queryset=Promotie.objects.annotate(economie_calculata=economie_bruta)
          .order_by("-economie_calculata", "data_sfarsit", "pk")
      )
  )
  
  # prefetch_promotii = Prefetch(
  #     "promotii",
  #     queryset=Promotie.objects
  #     .annotate(economie_calculata=economie_bruta)
  #     .order_by("-economie_calculata", "data_sfarsit", "pk"), 
  #     to_attr="cea_mai_buna_promotie"
  #     )
  
  # res = Produs.objects.prefetch_related(prefetch_promotii)
  
  for produs in produse:
      promotii = list(produs.promotii.all())
      cea_mai_buna_promotie = promotii[0] if promotii else None
      cea_mai_slaba_promotie = promotii[-1] if promotii else None
      nr_promotii = len(promotii)
      
      print(f"{produs.pk}: nr_promotii={nr_promotii}, discount_cel_mai_bun={cea_mai_buna_promotie.economie_calculata if cea_mai_buna_promotie else None}, discount_cel_mai_slab={cea_mai_slaba_promotie.economie_calculata if cea_mai_slaba_promotie else None}")      
          
  pprint(connection.queries[2:])