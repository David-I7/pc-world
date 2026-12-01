"""
Exemple progresive de interogari Django ORM folosind modelele din PC World.

Rulare (cand doresti sa il testezi):
    python manage.py runscript example_queries

Nota:
    Exemplele de scriere (save, create, update, delete, bulk_create, M2M) ruleaza
    intr-un bloc `transaction.atomic()` cu `transaction.set_rollback(True)` astfel
    incat baza de date reala sa ramana nemodificata.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.core.paginator import Paginator
from django.db import connection, reset_queries, transaction
from django.db.models import (
    Avg,
    Case,
    CharField,
    Count,
    DecimalField,
    Exists,
    ExpressionWrapper,
    F,
    Max,
    Min,
    OuterRef,
    Prefetch,
    Q,
    Subquery,
    Sum,
    Value,
    When,
    Window,
)
from django.db.models.functions import Coalesce, Concat, ExtractYear, Greatest, Least, Lower, Rank, Round
from django.utils import timezone

from ..models import (
    Brand,
    Categorie,
    Depozit,
    Laptop,
    PlacaVideo,
    Procesor,
    Produs,
    Promotie,
    Stoc,
)


def _sectiune(titlu: str) -> None:
    print(f"\n{'=' * 70}\n{titlu}\n{'=' * 70}")


# =============================================================================
# NIVEL 1: Citiri de baza (all, get, first, last, count, exists, values, slicing)
# =============================================================================
def nivel_1_citiri_de_baza() -> None:
    _sectiune("NIVEL 1: Citiri de baza")

    # 1. Toate produsele (QuerySet lazy - nu executa SQL pana nu e evaluat)
    toate_produsele = Produs.objects.all()
    print("Total produse:", toate_produsele.count())

    # 2. Primul / ultimul element (foloseste Meta.ordering = ['-data_lansare'])
    primul_produs = Produs.objects.first()
    ultimul_produs = Produs.objects.last()
    print("Primul:", primul_produs)
    print("Ultimul:", ultimul_produs)

    # 3. Verificare rapida de existenta (SELECT 1 ... LIMIT 1, mult mai rapid decat count() > 0)
    exista_laptopuri = Laptop.objects.exists()
    print("Exista laptopuri:", exista_laptopuri)

    # 4. get() - returneaza exact un obiect (arunca DoesNotExist / MultipleObjectsReturned)
    if primul_produs:
        produs_exact = Produs.objects.get(pk=primul_produs.pk)
        print("Gasit cu get():", produs_exact.nume)

    # 5. latest() / earliest() - bazat pe Meta.get_latest_by sau un camp dat
    cel_mai_nou = Produs.objects.latest("data_lansare")
    cel_mai_vechi = Produs.objects.earliest("data_lansare")
    print("Cel mai nou / vechi:", cel_mai_nou.nume, "/", cel_mai_vechi.nume)

    # 6. values() si values_list() - returneaza dict-uri / tupluri fara instantiere de modele
    primele_3_dict = list(Produs.objects.values("id", "nume", "pret")[:3])
    nume_branduri = list(Brand.objects.values_list("nume", flat=True)[:5])
    print("values():", primele_3_dict)
    print("values_list(flat=True):", nume_branduri)

    # 7. only() si defer() - incarca doar anumite coloane (sau amana coloane grele precum descriere)
    produse_light = list(Produs.objects.only("id", "nume", "pret")[:3])
    produse_fara_descriere = list(Produs.objects.defer("descriere", "taguri")[:3])
    print("only():", [p.nume for p in produse_light])
    print("defer():", [p.nume for p in produse_fara_descriere])


# =============================================================================
# NIVEL 2: Filtrare, exclude, lookup-uri, ArrayField si relatii
# =============================================================================
def nivel_2_filtrare_si_lookupuri() -> None:
    _sectiune("NIVEL 2: Filtrare, exclude, lookup-uri si relatii")

    # 1. Comparatii numerice, text (case-insensitive) si intervale
    laptopuri_midrange = Laptop.objects.filter(
        pret__gte=Decimal("3000.00"),
        pret__lte=Decimal("7000.00"),
        capacitate_ram__gte=16,
    ).exclude(sistem_de_operare=Laptop.SistemOperare.FARA_SISTEM)
    print("Laptopuri 3000-7000 RON cu OS si >=16GB RAM:", laptopuri_midrange.count())

    # 2. Lookup-uri pe string-uri si date
    procesoare_ryzen = Procesor.objects.filter(
        nume__icontains="ryzen",
        data_lansare__year__gte=2022,
    )
    print("Procesoare Ryzen >= 2022:", procesoare_ryzen.count())

    # 3. Lookup __in si __isnull
    placi_fara_descriere = PlacaVideo.objects.filter(
        memorie__in=[8, 12, 16],
        descriere__isnull=True,
    )
    print("Placi video 8/12/16GB fara descriere:", placi_fara_descriere.count())

    # 4. Lookup-uri specifice PostgreSQL ArrayField (`taguri`, `culori`)
    produse_gaming = Produs.objects.filter(taguri__contains=["gaming"])
    laptopuri_negru_sau_alb = Laptop.objects.filter(
        culori__overlap=[Laptop.Culori.NEGRU, Laptop.Culori.ALB]
    )
    print("Produse cu tag 'gaming':", produse_gaming.count())
    print("Laptopuri negre sau albe:", laptopuri_negru_sau_alb.count())

    # 5. Traversarea relatiilor (FK, M2M, OneToOne) + distinct() pentru a elimina duplicatele din JOIN
    produse_in_stoc_bucuresti = (
        Produs.objects.filter(
            stocuri__cantitate__gt=0,
            stocuri__depozit__adresa__oras__iexact="Bucuresti",
        )
        .distinct()
        .order_by("pret", "nume")
    )
    print("Produse in stoc in Bucuresti:", produse_in_stoc_bucuresti.count())

    # 6. Filtrare dupa relatie inversa (Brand -> produse)
    branduri_cu_placi_video = (
        Brand.objects.filter(produse__tip_produs=Produs.TipProdus.PLACA_VIDEO)
        .distinct()
        .order_by("nume")
    )
    print("Branduri cu placi video:", list(branduri_cu_placi_video.values_list("nume", flat=True)))


# =============================================================================
# NIVEL 3: Scrieri CRUD (save, create, get_or_create, update, delete, bulk, M2M)
# =============================================================================
def nivel_3_operatii_scriere_crud() -> None:
    _sectiune("NIVEL 3: CRUD, bulk operations si M2M (cu rollback automat)")

    with transaction.atomic():
        # 1. save() pe o instanta noua
        brand_nou = Brand(nume="Brand Demo ORM", website_url="https://example.com")
        brand_nou.save()

        # 2. create() - creeaza si salveaza intr-un singur pas
        categorie_noua = Categorie.objects.create(
            nume="Categorie Demo ORM",
            descriere="Categorie temporara pentru exemple ORM.",
            culoare="#1A2B3C",
        )

        # 3. get_or_create() - evita duplicatele
        brand_gasit, creat = Brand.objects.get_or_create(
            nume="Brand Demo ORM",
            defaults={"website_url": "https://fallback.example.com"},
        )
        print(f"get_or_create -> {brand_gasit.nume}, creat={creat}")

        # 4. update_or_create() - actualizeaza daca exista, altfel creeaza
        categorie_actualizata, creat_cat = Categorie.objects.update_or_create(
            nume="Categorie Demo ORM",
            defaults={
                "descriere": "Descriere actualizata cu update_or_create.",
                "culoare": "#ABCDEF",
            },
        )
        print(f"update_or_create -> {categorie_actualizata.culoare}, creat={creat_cat}")

        # 5. Modificare si save(update_fields=[...]) - face UPDATE doar pe coloana specificata
        brand_nou.website_url = "https://updated.example.com"
        brand_nou.save(update_fields=["website_url"])

        # 6. bulk_create() - insereaza mai multe inregistrari intr-un singur SQL INSERT
        # Nota: pentru modele cu multi-table inheritance (Laptop/Procesor), Django nu permite
        # bulk_create direct; se foloseste pe modele standard precum Brand, Promotie, Stoc etc.
        now = timezone.now()
        promotii_create = Promotie.objects.bulk_create(
            [
                Promotie(
                    nume="Demo Flash 10%",
                    descriere="Promotie demo procentuala",
                    data_inceput=now - timedelta(days=1),
                    data_sfarsit=now + timedelta(days=5),
                    tip_discount=Promotie.TipDiscount.PROCENT,
                    discount=10,
                ),
                Promotie(
                    nume="Demo Voucher 200 RON",
                    descriere="Promotie demo suma fixa",
                    data_inceput=now - timedelta(days=1),
                    data_sfarsit=now + timedelta(days=3),
                    tip_discount=Promotie.TipDiscount.SUMA,
                    discount=200,
                ),
            ]
        )
        print("bulk_create promotii:", len(promotii_create))

        # 7. bulk_update() - actualizeaza mai multe obiecte dintr-un singur SQL UPDATE
        for promo in promotii_create:
            promo.descriere += " [actualizat]"
        Promotie.objects.bulk_update(promotii_create, ["descriere"])

        # 8. QuerySet.update() - actualizare directa in SQL (nu apeleaza save() sau signals)
        nr_modificate = Promotie.objects.filter(nume__startswith="Demo ").update(
            data_sfarsit=F("data_sfarsit") + timedelta(days=2)
        )
        print("Promotii actualizate cu .update():", nr_modificate)

        # 9. Operatii ManyToMany (add, set, remove, clear)
        produs_demo = Produs.objects.create(
            nume="Produs Demo ORM",
            brand=brand_nou,
            pret=Decimal("1999.99"),
            tip_produs=Produs.TipProdus.PROCESOR,
            durata_garantie=timedelta(days=730),
            slug="produs-demo-orm-temp",
            cod_producator="DEMO-001",
            data_lansare=date.today(),
            taguri=["demo", "test"],
        )
        categorie_noua.produse.add(produs_demo)
        promotii_create[0].produse.set([produs_demo])
        categorie_noua.produse.remove(produs_demo)
        promotii_create[0].produse.clear()

        # 10. delete() - stergere instanta sau QuerySet
        nr_sterse, detalii = Promotie.objects.filter(nume__startswith="Demo ").delete()
        print("Sterse cu .delete():", nr_sterse, detalii)

        # Anulam toate modificarile din aceasta tranzactie pentru a pastra DB curata
        transaction.set_rollback(True)
        print("Rollback aplicat - baza de date a ramas nemodificata.")


# =============================================================================
# NIVEL 4: Expresii F() si obiecte Q() pentru logica complexa
# =============================================================================
def nivel_4_expresii_f_si_q() -> None:
    _sectiune("NIVEL 4: Expresii F() si obiecte Q()")

    # 1. Q() cu OR (|), AND (&) si NOT (~)
    filtru_complex = (
        Q(tip_produs=Produs.TipProdus.LAPTOP, pret__lte=Decimal("5000.00"))
        | Q(tip_produs=Produs.TipProdus.PLACA_VIDEO, pret__lte=Decimal("3500.00"))
    ) & ~Q(brand__nume__iexact="NoName")

    rezultate_q = Produs.objects.filter(filtru_complex).order_by("pret")
    print("Produse filtrate cu Q():", rezultate_q.count())

    # 2. F() pentru compararea a doua campuri din acelasi tabel
    # Ex: procesoare cu Hyper-Threading / SMT (numar_threaduri > numar_nuclee)
    procesoare_smt = Procesor.objects.filter(numar_threaduri__gt=F("numar_nuclee"))
    print("Procesoare cu threaduri > nuclee:", procesoare_smt.count())

    # 3. F() in expresii aritmetice (calcul pret fara TVA 19% direct in SQL)
    produse_fara_tva = Produs.objects.annotate(
        pret_fara_tva=Round(
            ExpressionWrapper(
                F("pret") / Value(Decimal("1.19")),
                output_field=DecimalField(max_digits=10, decimal_places=2),
            ),
            precision=2,
        )
    )[:5]
    for p in produse_fara_tva:
        print(f"  {p.nume}: {p.pret} RON (fara TVA: {p.pret_fara_tva} RON)")


# =============================================================================
# NIVEL 5: aggregate(), annotate() si GROUP BY (values + annotate)
# =============================================================================
def nivel_5_agregari_si_grupare() -> None:
    _sectiune("NIVEL 5: aggregate(), annotate() si GROUP BY")

    # 1. aggregate() - returneaza un singur dict cu statistici globale pe intregul QuerySet
    statistici = Produs.objects.aggregate(
        total=Count("id"),
        pret_minim=Min("pret"),
        pret_maxim=Max("pret"),
        pret_mediu=Round(Avg("pret"), precision=2),
        nr_scumpe=Count("id", filter=Q(pret__gte=Decimal("5000.00"))),
    )
    print("Statistici globale produse:", statistici)

    # 2. annotate() per obiect - stoc total per produs + filtrare pe campul adnotat (HAVING in SQL)
    produse_cu_stoc_mare = (
        Produs.objects.annotate(
            stoc_total=Coalesce(Sum("stocuri__cantitate"), Value(0)),
            nr_depozite=Count("stocuri__depozit", filter=Q(stocuri__cantitate__gt=0), distinct=True),
        )
        .filter(stoc_total__gt=0)
        .order_by("-stoc_total")[:5]
    )
    for p in produse_cu_stoc_mare:
        print(f"  {p.nume}: stoc={p.stoc_total} buc. in {p.nr_depozite} depozite")

    # 3. GROUP BY cu values(...).annotate(...) - statistici per tip_produs
    pe_tip = (
        Produs.objects.values("tip_produs")
        .annotate(
            numar=Count("id"),
            pret_mediu=Round(Avg("pret"), precision=2),
            pret_min=Min("pret"),
            pret_max=Max("pret"),
        )
        .order_by("-numar")
    )
    print("Statistici pe tip_produs:")
    for rand in pe_tip:
        print(" ", rand)


# =============================================================================
# NIVEL 6: Case / When si functii SQL (Concat, Lower, ExtractYear, Coalesce)
# =============================================================================
def nivel_6_case_when_si_functii_db() -> None:
    _sectiune("NIVEL 6: Case/When si functii de baza de date")

    produse_clasificate = Produs.objects.select_related("brand").annotate(
        segment_pret=Case(
            When(pret__lt=Decimal("1500.00"), then=Value("Buget")),
            When(pret__lt=Decimal("4500.00"), then=Value("Mid-Range")),
            default=Value("Premium"),
            output_field=CharField(),
        ),
        eticheta=Concat(
            F("brand__nume"),
            Value(" - "),
            F("nume"),
            output_field=CharField(),
        ),
        nume_mic=Lower("nume"),
        an_lansare=ExtractYear("data_lansare"),
    )[:5]

    for p in produse_clasificate:
        print(f"  [{p.segment_pret}] {p.eticheta} ({p.an_lansare}) - {p.pret} RON")


# =============================================================================
# NIVEL 7: Optimizare (select_related, prefetch_related, Prefetch cu to_attr)
# =============================================================================
def nivel_7_optimizare_relatii() -> None:
    _sectiune("NIVEL 7: select_related si prefetch_related (evitarea N+1)")

    now = timezone.now()
    reset_queries()

    # select_related -> SQL JOIN (pentru ForeignKey / OneToOne / multi-table inheritance)
    # prefetch_related -> interogare separata + combinare in Python (pentru M2M / reverse FK)
    produse_optimizate = list(
        Produs.objects.select_related("brand")
        .prefetch_related(
            "categorii",
            Prefetch(
                "promotii",
                queryset=Promotie.objects.filter(data_inceput__lte=now, data_sfarsit__gte=now),
                to_attr="promotii_active",
            ),
            Prefetch(
                "stocuri",
                queryset=Stoc.objects.filter(cantitate__gt=0).select_related("depozit__adresa"),
                to_attr="stocuri_disponibile",
            ),
        )[:5]
    )

    for p in produse_optimizate:
        categorii = [c.nume for c in p.categorii.all()]
        countCategorii = p.categorii.count()
        promotii = [pr.nume for pr in p.promotii_active]
        countPromotii = len(p.promotii_active)
        orase = [s.depozit.adresa.oras for s in p.stocuri_disponibile]
        countStocuri = p.stocuri_disponibile.count()
        print(
            f"  {p.brand.nume} {p.nume} | categorii({countCategorii})={categorii} | "
            f"stocuri({countStocuri})={orase} | "
            f"promotii({countPromotii})={promotii} | orase_stoc={orase}"
        )

    print(f"Total query-uri SQL executate (fara N+1): {len(connection.queries)}")


# =============================================================================
# NIVEL 8: Subquery, OuterRef si Exists
# =============================================================================
def nivel_8_subqueries_si_exists() -> None:
    _sectiune("NIVEL 8: Subquery, OuterRef si Exists")

    now = timezone.now()

    # 1. Exists() - verifica eficient daca produsul are cel putin o promotie activa
    promotii_active_sq = Promotie.objects.filter(
        produse=OuterRef("pk"),
        data_inceput__lte=now,
        data_sfarsit__gte=now,
    )

    # 2. Subquery() - aduce numele depozitului cu cel mai mare stoc pentru fiecare produs
    cel_mai_mare_stoc_sq = (
        Stoc.objects.filter(produs=OuterRef("pk"), cantitate__gt=0)
        .order_by("-cantitate", "id")
        .values("depozit__nume")[:1]
    )

    produse = (
        Produs.objects.annotate(
            are_promotie_activa=Exists(promotii_active_sq),
            depozit_principal=Coalesce(Subquery(cel_mai_mare_stoc_sq), Value("Fara stoc")),
        )
        .order_by("-are_promotie_activa", "pret")[:6]
    )

    for p in produse:
        print(
            f"  {p.nume} | promotie_activa={p.are_promotie_activa} | "
            f"depozit_principal={p.depozit_principal}"
        )


# =============================================================================
# NIVEL 9: Window Functions (Rank, Avg peste partitii fara a colapsa randurile)
# =============================================================================
def nivel_9_window_functions() -> None:
    _sectiune("NIVEL 9: Window Functions (clasament in cadrul fiecarui tip_produs)")

    produse_cu_rang = (
        Produs.objects.annotate(
            rang_in_tip=Window(
                expression=Rank(),
                partition_by=[F("tip_produs")],
                order_by=F("pret").desc(),
            ),
            pret_mediu_tip=Window(
                expression=Avg("pret"),
                partition_by=[F("tip_produs")],
            ),
        )
        .order_by("tip_produs", "rang_in_tip")[:9]
    )

    for p in produse_cu_rang:
        print(
            f"  [{p.tip_produs}] #{p.rang_in_tip} {p.nume}: "
            f"{p.pret} RON (media categoriei: {p.pret_mediu_tip:.2f} RON)"
        )


# =============================================================================
# NIVEL 10: Query complet (Subquery promotie + pret efectiv + stoc + Paginator)
# =============================================================================
def nivel_10_paginare_cu_pret_efectiv() -> None:
    _sectiune("NIVEL 10: Query complet cu Subquery pret efectiv + stoc + Paginator")

    now = timezone.now()
    zero_dec = Decimal("0.00")
    suta_dec = Decimal("100.00")
    pret_field = DecimalField(max_digits=10, decimal_places=2)

    # Calculul celei mai bune economii in SQL printr-un Subquery corelat
    # (evita produsul cartezian cu Sum('stocuri__cantitate'))
    economie_bruta = Case(
        When(
            tip_discount=Promotie.TipDiscount.PROCENT,
            then=Round(
                ExpressionWrapper(
                    OuterRef("pret") * F("discount") / Value(suta_dec),
                    output_field=pret_field,
                ),
                precision=2,
            ),
        ),
        When(
            tip_discount=Promotie.TipDiscount.SUMA,
            then=ExpressionWrapper(F("discount"), output_field=pret_field),
        ),
        default=Value(zero_dec),
        output_field=pret_field,
    )

    cea_mai_buna_promotie_sq = (
        Promotie.objects.filter(
            produse=OuterRef("pk"),
            data_inceput__lte=now,
            data_sfarsit__gte=now,
        )
        .annotate(
            economie_calculata=economie_bruta
        )
        .order_by("-economie_calculata", "data_sfarsit", "pk")
    )

    economie_sq = Coalesce(
        Subquery(cea_mai_buna_promotie_sq.values("economie_calculata")[:1], output_field=pret_field),
        Value(zero_dec),
        output_field=pret_field,
    )

    qs = (
        Produs.objects.select_related("brand")
        .annotate(
            stoc_total=Coalesce(Sum("stocuri__cantitate"), Value(0)),
            pret_efectiv=Greatest(
                ExpressionWrapper(F("pret") - economie_sq, output_field=pret_field),
                Value(zero_dec),
                output_field=pret_field,
            ),
            nume_promotie_activa=Subquery(cea_mai_buna_promotie_sq.values("nume")[:1]),
        )
        # IMPORTANT: order_by() se aplica INAINTE de Paginator pentru ordonare globala
        .order_by("pret_efectiv", "id")
    )

    # Inspectare SQL generat fara a-l executa:
    # print(qs.query)

    paginator = Paginator(qs, per_page=5)
    pagina = paginator.get_page(1)
    print(f"Pagina {pagina.number}/{paginator.num_pages} (total: {paginator.count} produse)")
    for p in pagina.object_list:
        promo_txt = f" | promotie: {p.nume_promotie_activa}" if p.nume_promotie_activa else ""
        print(
            f"  {p.brand.nume} {p.nume}: pret={p.pret} RON -> "
            f"pret_efectiv={p.pret_efectiv} RON | stoc={p.stoc_total}{promo_txt}"
        )


def run() -> None:
    nivel_1_citiri_de_baza()
    nivel_2_filtrare_si_lookupuri()
    nivel_3_operatii_scriere_crud()
    nivel_4_expresii_f_si_q()
    nivel_5_agregari_si_grupare()
    nivel_6_case_when_si_functii_db()
    nivel_7_optimizare_relatii()
    nivel_8_subqueries_si_exists()
    nivel_9_window_functions()
    nivel_10_paginare_cu_pret_efectiv()
