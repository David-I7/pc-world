from django import forms
from app.models import Laptop, Produs, Categorie, Brand
from ...form import is_valid_min_max, strip_whitespace, text_input, number_input, select_input, date_input, checkbox_multiple_input, validate_min_max
from datetime import date, timedelta
from django.core.validators import MinValueValidator

class ProdusFilterForm(forms.Form):
    # Inputuri de cautare
    nume = forms.CharField(
        max_length=100,
        required=False,
        label='Nume produs',
        widget=text_input('ex: ThinkPad, Ryzen...'),
    )
    descriere = forms.CharField(
        max_length=10000,
        required=False,
        label='Descriere',
        widget=text_input('Cuvinte cheie în descriere'),
    )
    cod_producator = forms.CharField(
        max_length=100,
        required=False,
        label='Cod producător',
        widget=text_input('ex: RTX4070, 21H1...'),
    )
    
    # Inputuri Foreign key
    brand = forms.ModelChoiceField(
        queryset=Brand.objects.all(),
        required=False,
        empty_label='Toate brandurile',
        label='Brand',
        widget=select_input(),
    )
    tip_produs = forms.ChoiceField(
        required=False,
        label='Tip produs',
        choices=[('', 'Toate tipurile')] + list(Produs.TipProdus.choices),
        widget=select_input(),
    )
    categorie = forms.ModelChoiceField(
        queryset=Categorie.objects.all(),
        required=False,
        empty_label='Toate categoriile',
        label='Categorie',
        widget=select_input(),
    )
    
    # Pret
    pret_min = forms.IntegerField(
        required=False,
        min_value=0,
        label='Preț minim',
        widget=number_input('Preț minim RON', step='1', min_val='0'),
    )
    pret_max = forms.IntegerField(
        required=False,
        min_value=0,
        label='Preț maxim',
        widget=number_input('Preț maxim RON', step='1', min_val='0'),
    )
    
    # Data lansare & garantie
    data_lansare_min = forms.DateField(
        required=False,
        label='Dată lansare (de la)',
        widget=date_input(),
    )
    data_lansare_max = forms.DateField(
        required=False,
        label='Dată lansare (până la)',
        widget=date_input(),
    )
    durata_garantie_min = forms.IntegerField(
        required=False,
        min_value=0,
        label='Garanție minimă (luni)',
        widget=number_input('Garanție minimă (luni)', step='1', min_val='0'),
    )
    durata_garantie_max = forms.IntegerField(
        required=False,
        min_value=0,
        label='Garanție maximă (luni)',
        widget=number_input('Garanție maximă (luni)', step='1', min_val='0'),
    ) 
    
    _fieldsets =  [
      ('Căutare', ['nume', 'descriere', 'cod_producator']),
      ('Brand & Categorie', ['brand', 'tip_produs', 'categorie']),
      ('Preț', ['pret_min', 'pret_max']),
      (
        'Dată lansare & Garanție',
        [
          'data_lansare_min',
          'data_lansare_max',
          'durata_garantie_min',
          'durata_garantie_max',
        ],
      ),
    ]
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = date.today().isoformat()
        self.fields['data_lansare_min'].widget.attrs['max'] = today
        self.fields['data_lansare_max'].widget.attrs['max'] = today

    def apply_filters(self, qs):
        if not self.is_valid():
            return qs
        active_filters = self.get_active_filters()
        for field_name, value in active_filters.items():
            if field_name == 'nume':
                qs = qs.filter(nume__icontains=value)
            elif field_name == 'descriere':
                qs = qs.filter(descriere__icontains=value)
            elif field_name == 'cod_producator':
                qs = qs.filter(cod_producator__icontains=value)
            
            elif field_name == 'brand':
                qs = qs.filter(brand=value)
            elif field_name == 'tip_produs':
                qs = qs.filter(tip_produs=value)
            elif field_name == 'categorie':
                qs = qs.filter(categorii=value)
                
            elif field_name == 'data_lansare_min':
                qs = qs.filter(data_lansare__gte=value)
            elif field_name == 'data_lansare_max':
                qs = qs.filter(data_lansare__lte=value)
            elif field_name == 'durata_garantie_min':
                qs = qs.filter(durata_garantie__gte=timedelta(days=value * 30))
            elif field_name == 'durata_garantie_max':
                qs = qs.filter(durata_garantie__lte=timedelta(days=value * 30))
        return qs
    
    def get_active_filters(self):
        if not self.is_bound:
            return {}
        if getattr(self, '_active_filters', None) is not None:
            return self._active_filters #type: ignore
        if not hasattr(self, 'cleaned_data'):
            self.is_valid()
        active_filters = {}
        for name, value in self.cleaned_data.items():
            if value not in (None, '', [], ()):
                active_filters[name] = value
        self._active_filters = active_filters
        return active_filters

    def get_active_query_params(self):
        query_params = {}
        for name, value in self.get_active_filters().items():
            if isinstance(value, (list, tuple)):
                raw_values = (
                    [v for v in self.data.getlist(name) if v != ''] # type: ignore
                    if hasattr(self.data, 'getlist')
                    else list(value)
                )
                if raw_values:
                    query_params[name] = raw_values
            else:
                raw_val = self.data.get(name)
                if raw_val not in (None, ''):
                    query_params[name] = raw_val.strip() if isinstance(raw_val, str) else raw_val
        return query_params
    
    def has_active_filters(self):
        return self.is_bound and len(self.get_active_filters()) > 0
      
    def has_active_filter(self, field_name):
        return field_name in self.get_active_filters()

    def get_fieldsets(self):
        fieldsets = self._create_initial_fieldsets()
        modified_fieldsets = []
        for title, field_names in fieldsets:
            fields = [self[name] for name in field_names if name in self.fields]
            has_active = any(
                self.has_active_filter(field.name)
                for field in fields
            )
            has_errors = any(bool(field.errors) for field in fields)
            modified_fieldsets.append({
                'title': title,
                'fields': fields,
                'has_active': has_active,
                'has_errors': has_errors,
            })
        return modified_fieldsets
      
    def _create_initial_fieldsets(self):
       return ProdusFilterForm._fieldsets
      
    def clean_nume(self):
        return strip_whitespace(self.cleaned_data.get('nume'))
      
    def clean_descriere(self):
        return strip_whitespace(self.cleaned_data.get('descriere'))
      
    def clean_cod_producator(self):
        return strip_whitespace(self.cleaned_data.get('cod_producator'))
      
    def clean_data_lansare_max(self):
        data_lansare_max = self.cleaned_data.get('data_lansare_max')
        validate_min_max(data_lansare_max, date.today(),'Data lansării maxime nu poate fi mai mare decât data de astăzi.')
        return data_lansare_max
        
    def clean_data_lansare_min(self):
        data_lansare_min = self.cleaned_data.get('data_lansare_min')
        validate_min_max(data_lansare_min, date.today(),'Data lansării minime nu poate fi mai mare decât data de astăzi.')

        return data_lansare_min
      
    def clean(self):
      cleaned_data = super().clean()
      
      # Pret minim nu poate fi mai mare decat pret maxim
      if not is_valid_min_max(cleaned_data.get('pret_min'), cleaned_data.get('pret_max')):
          self.add_error('pret_min', 'Prețul minim nu poate fi mai mare decât prețul maxim.')
      # Data lansarii minime nu poate fi mai mare decat data lansarii maxime
      if not is_valid_min_max(cleaned_data.get('data_lansare_min'), cleaned_data.get('data_lansare_max')):
          self.add_error('data_lansare_min', 'Data lansării minime nu poate fi mai mare decât data lansării maxime.')
      # Durata garantiei minime nu poate fi mai mare decat durata garantiei maxime
      if not is_valid_min_max(cleaned_data.get('durata_garantie_min'), cleaned_data.get('durata_garantie_max')):
          self.add_error('durata_garantie_min', 'Durata garanției minime nu poate fi mai mare decât durata garanției maxime.')
      
      return cleaned_data


class LaptopFilterForm(ProdusFilterForm):
  
    culori = forms.MultipleChoiceField(
        required=False,
        label='Culori disponibile',
        choices=Laptop.Culori.choices,
        widget=checkbox_multiple_input(),
    )
    
    nume_procesor = forms.CharField(
        max_length=100,
        required=False,
        label='Nume procesor',
        widget=text_input('ex: Intel Core i7, AMD Ryzen 5...'),
    )
    
    placa_video = forms.CharField(
        max_length=100,
        required=False,
        label='Placă video',
        widget=text_input('ex: NVIDIA GeForce RTX 4070, AMD Radeon RX 6800...'),
    )
    
    capacitate_ram_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='Memorie RAM minimă (GB)',
        widget=number_input('Memorie RAM minimă (GB)', step='1', min_val='1')
    )
    
    capacitate_ram_max = forms.IntegerField(
        required=False,
        min_value=1,
        label='Memorie RAM maximă (GB)',
        widget=number_input('Memorie RAM maximă (GB)', step='1', min_val='1')
    )
    
    capacitate_stocare_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='Capacitate stocare minimă (GB)',
        widget=number_input('Capacitate stocare minimă (GB)', step='1', min_val='1')
    )
    
    capacitate_stocare_max = forms.IntegerField(
            required=False,
            min_value=1,
            label='Capacitate stocare maximă (GB)',
            widget=number_input('Capacitate stocare maximă (GB)', step='1', min_val='1')
    )
    
    tip_stocare = forms.ChoiceField(
        required=False,
        label='Tip stocare',
        choices=[('', 'Toate tipurile')] + list(Laptop.TipStocare.choices),
        widget=select_input(),
    )
    
    sistem_de_operare = forms.ChoiceField(
        required=False,
        label='Sistem de operare',
        choices=[('', 'Toate sistemele')] + list(Laptop.SistemOperare.choices),
        widget=select_input()
    )
    
    greutate_min = forms.DecimalField(
        required=False,
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        label='Greutate minimă (kg)',
        widget=number_input('Greutate minimă (kg)', step='0.01', min_val='0.01')
    )
    
    greutate_max = forms.DecimalField(
        required=False,
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        label='Greutate maximă (kg)',
        widget=number_input('Greutate maximă (kg)', step='0.01', min_val='0.01')
    )
    
    dimensiune_ecran_min = forms.DecimalField(
        required=False,
        max_digits=4,
        decimal_places=2,
        label='Dimensiune ecran minimă (inch)',
        validators=[MinValueValidator(0)],
        widget=number_input('Dimensiune ecran minimă (inch)', step='0.01', min_val='0.01')
    )
    
    dimensiune_ecran_max = forms.DecimalField(
        required=False,
        max_digits=4,
        decimal_places=2,
        label='Dimensiune ecran maximă (inch)',
        validators=[MinValueValidator(0)],
        widget=number_input('Dimensiune ecran maximă (inch)', step='0.01', min_val='0.01')
    )
    
    rezolutie_ecran = forms.ChoiceField(
        required=False,
        label='Rezoluție ecran',
        choices=[('', 'Toate rezoluțiile')] + list(Laptop.RezolutieEcran.choices),
        widget=select_input()
    )
    
    rata_refresh_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='Rată de refresh minimă (Hz)',
        widget=number_input('Rată de refresh minimă (Hz)', step='1', min_val='1')
    )
    
    rata_refresh_max = forms.IntegerField(
        required=False,
        min_value=1,
        label='Rată de refresh maximă (Hz)',
        widget=number_input('Rată de refresh maximă (Hz)', step='1', min_val='1')
    )
    
    _fieldsets = [
        (
            'Specificații Laptop',
            ['nume_procesor','placa_video','capacitate_ram_min','capacitate_ram_max','capacitate_stocare_min','capacitate_stocare_max','tip_stocare','sistem_de_operare'],
        ),
        (
            'Ecran & Design',
            ['dimensiune_ecran_min','dimensiune_ecran_max','rezolutie_ecran','rata_refresh_min','rata_refresh_max','greutate_min','greutate_max','culori'],
        ),
    ]
    
    def apply_filters(self, qs):
        if not self.is_valid():
            return qs
          
        qs = super().apply_filters(qs)
        
        active_filters = self.get_active_filters()
        for field_name, value in active_filters.items():
            if field_name == 'nume_procesor':
                qs = qs.filter(nume_procesor__icontains=value)
            elif field_name == 'placa_video':
                qs = qs.filter(placa_video__icontains=value)
            elif field_name == 'capacitate_ram_min':
                qs = qs.filter(capacitate_ram__gte=value)
            elif field_name == 'capacitate_ram_max':
                qs = qs.filter(capacitate_ram__lte=value)
            elif field_name == 'capacitate_stocare_min':
                qs = qs.filter(capacitate_stocare__gte=value)
            elif field_name == 'capacitate_stocare_max':
                qs = qs.filter(capacitate_stocare__lte=value)
            elif field_name == 'tip_stocare':
                qs = qs.filter(tip_stocare=value)
            elif field_name == 'sistem_de_operare':
                qs = qs.filter(sistem_de_operare=value)
            
            elif field_name == 'dimensiune_ecran_min':
                qs = qs.filter(dimensiune_ecran__gte=value)
            elif field_name == 'dimensiune_ecran_max':
                qs = qs.filter(dimensiune_ecran__lte=value)
            elif field_name == 'rezolutie_ecran':
                qs = qs.filter(rezolutie_ecran=value)
            elif field_name == 'rata_refresh_min':
                qs = qs.filter(rata_refresh__gte=value)
            elif field_name == 'rata_refresh_max':
                qs = qs.filter(rata_refresh__lte=value)
            elif field_name == 'greutate_min':
                qs = qs.filter(greutate__gte=value)
            elif field_name == 'greutate_max':
                qs = qs.filter(greutate__lte=value)
            elif field_name == 'culori':
                qs = qs.filter(culori__overlap=value)   
        
        return qs 
                
    def _create_initial_fieldsets(self):
      parent_fieldsets = super()._create_initial_fieldsets()
      return parent_fieldsets + LaptopFilterForm._fieldsets
    
    def clean_nume_procesor(self):
        return strip_whitespace(self.cleaned_data.get('nume_procesor'))
      
    def clean_placa_video(self):
        return strip_whitespace(self.cleaned_data.get('placa_video'))
  
      
    def clean(self):
      cleaned_data = super().clean()
      
      # Capacitate RAM minimă nu poate fi mai mare decât capacitate RAM maximă
      if not is_valid_min_max(cleaned_data.get('capacitate_ram_min'), cleaned_data.get('capacitate_ram_max')):
          self.add_error('capacitate_ram_min', 'Capacitatea RAM minimă nu poate fi mai mare decât capacitatea RAM maximă.')
      # Dimensiune ecran minimă nu poate fi mai mare decât dimensiune ecran maximă
      if not is_valid_min_max(cleaned_data.get('dimensiune_ecran_min'), cleaned_data.get('dimensiune_ecran_max')):
          self.add_error('dimensiune_ecran_min', 'Dimensiunea ecranului minimă nu poate fi mai mare decât dimensiunea ecranului maximă.')
      # Greutate minimă nu poate fi mai mare decât greutate maximă
      if not is_valid_min_max(cleaned_data.get('greutate_min'), cleaned_data.get('greutate_max')):
          self.add_error('greutate_min', 'Greutatea minimă nu poate fi mai mare decât greutatea maximă.')
      # Rată de refresh minimă nu poate fi mai mare decât rata de refresh maximă
      if not is_valid_min_max(cleaned_data.get('rata_refresh_min'), cleaned_data.get('rata_refresh_max')):
          self.add_error('rata_refresh_min', 'Rata de refresh minimă nu poate fi mai mare decât rata de refresh maximă.')
      # Capacitate stocare minimă nu poate fi mai mare decât capacitate stocare maximă
      if not is_valid_min_max(cleaned_data.get('capacitate_stocare_min'), cleaned_data.get('capacitate_stocare_max')):
          self.add_error('capacitate_stocare_min', 'Capacitatea de stocare minimă nu poate fi mai mare decât capacitatea de stocare maximă.')
      
      return cleaned_data
    
class PlacaVideoFilterForm(ProdusFilterForm):
    model = forms.CharField(
        required=False,
        label='Model GPU',
        max_length=50,
        widget=text_input('ex: RTX 4070, RX 7800 XT'),
    )
   
    tip_memorie = forms.CharField(
        required=False,
        label='Tip memorie',
        max_length=50,
        widget=text_input('ex: GDDR6, GDDR6X'),
    )
    
    interfata = forms.CharField(
        required=False,
        label='Interfață',
        max_length=50,
        widget=text_input('ex: PCIe 4.0 x16'),
    )
    memorie_min = forms.IntegerField(
        required=False,
        label='Memorie VRAM minimă (GB)',
        min_value=1,
        widget=number_input('Min GB', step='1', min_val='1'),
    )
    memorie_max = forms.IntegerField(
        required=False,
        label='Memorie VRAM maximă (GB)',
        min_value=1,
        widget=number_input('Max GB', step='1', min_val='1'),
    )
    frecventa_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='Frecvență minimă (MHz)',
        widget=number_input('Min MHz', step='1', min_val='1'),
    )
    frecventa_max = forms.IntegerField(
        required=False,
        min_value=1,
        label='Frecvență maximă (MHz)',
        widget=number_input('Max MHz', step='1', min_val='1'),
    )
    
    _fieldsets = [
        (
            'Specificații Placă Video',
            [
                'model',
                'memorie_min',
                'memorie_max',
                'tip_memorie',
                'frecventa_min',
                'frecventa_max',
                'interfata',
            ],
        ),
    ]
    
    def _create_initial_fieldsets(self):
        parent_fieldsets = super()._create_initial_fieldsets()
        return parent_fieldsets + PlacaVideoFilterForm._fieldsets
      
    def clean_model(self):
        return strip_whitespace(self.cleaned_data.get('model'))
    
    def clean_tip_memorie(self):
        return strip_whitespace(self.cleaned_data.get('tip_memorie'))
    
    def clean_interfata(self):
        return strip_whitespace(self.cleaned_data.get('interfata'))
      
    def clean(self):
      cleaned_data = super().clean()
      
      # Memorie VRAM minimă nu poate fi mai mare decât memorie VRAM maximă
      if not is_valid_min_max(cleaned_data.get('memorie_min'), cleaned_data.get('memorie_max')):
          self.add_error('memorie_min', 'Memoria VRAM minimă nu poate fi mai mare decât memoria VRAM maximă.')
      # Frecvență minimă nu poate fi mai mare decât frecvență maximă
      if not is_valid_min_max(cleaned_data.get('frecventa_min'), cleaned_data.get('frecventa_max')):
          self.add_error('frecventa_min', 'Frecvența minimă nu poate fi mai mare decât frecvența maximă.')
      
      return cleaned_data
    
    def apply_filters(self, qs):
        if not self.is_valid():
            return qs
          
        qs = super().apply_filters(qs)
        
        active_filters = self.get_active_filters()
        for field_name, value in active_filters.items():
            if field_name == 'model':
                qs = qs.filter(model__icontains=value)
            elif field_name == 'tip_memorie':
                qs = qs.filter(tip_memorie__icontains=value)
            elif field_name == 'interfata':
                qs = qs.filter(interfata__icontains=value)
            elif field_name == 'memorie_min':
                qs = qs.filter(memorie__gte=value)
            elif field_name == 'memorie_max':
                qs = qs.filter(memorie__lte=value)
            elif field_name == 'frecventa_min':
                qs = qs.filter(frecventa__gte=value)
            elif field_name == 'frecventa_max':
                qs = qs.filter(frecventa__lte=value)
        
        return qs

class ProcesorFilterForm(ProdusFilterForm):
    serie = forms.CharField(
        required=False,
        max_length=50,
        label='Serie',
        widget=text_input('ex: Core i7, Ryzen 5'),
    )
    
    socket = forms.CharField(
        required=False,
        max_length=50,
        label='Socket',
        widget=text_input('ex: AM5, LGA1700'),
    )
    
    nucleu = forms.CharField(
        required=False,
        label='Nucleu',
        max_length=100,
        widget=text_input('ex: Raphael, Raptor Lake'),
    )
    
    numar_nuclee_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='Nuclee minim',
        widget=number_input('Min', step='1', min_val='1'),
    )
    
    numar_nuclee_max = forms.IntegerField(
        required=False,
        min_value=1,
        label='Nuclee maxim',
        widget=number_input('Max', step='1', min_val='1'),
    )
    
    numar_threaduri_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='Thread-uri minim',
        widget=number_input('Min', step='1', min_val='1'),
    )
    
    numar_threaduri_max = forms.IntegerField(
        required=False,
        min_value=1,
        label='Thread-uri maxim',
        widget=number_input('Max', step='1', min_val='1'),
    )
    
    frecventa_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='Frecvență minimă (MHz)',
        widget=number_input('Min MHz', step='1', min_val='1'),
    )
    
    frecventa_max = forms.IntegerField(
        required=False,
        min_value=1,
        label='Frecvență maximă (MHz)',
        widget=number_input('Max MHz', step='1', min_val='1'),
    )
    
    putere_totala_disipata_min = forms.IntegerField(
        required=False,
        min_value=1,
        label='TDP minim (W)',
        widget=number_input('Min W', step='1', min_val='1'),
    )
    
    putere_totala_disipata_max = forms.IntegerField(
        required=False,
        min_value=1,
        label='TDP maxim (W)',
        widget=number_input('Max W', step='1', min_val='1'),
    )
    
    memorie_cache_l1_min = forms.DecimalField(
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=10,
        label='Cache L1 minim (KB)',
        widget=number_input('Min KB', step='0.01', min_val='0'),
    )
    
    memorie_cache_l1_max = forms.DecimalField(
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=10,
        label='Cache L1 maxim (KB)',
        widget=number_input('Max KB', step='0.01', min_val='0'),
    )
    
    memorie_cache_l2_min = forms.DecimalField(
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=10,
        label='Cache L2 minim (KB)',
        widget=number_input('Min KB', step='0.01', min_val='0'),
    )
    
    memorie_cache_l2_max = forms.DecimalField(
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=10,
        label='Cache L2 maxim (KB)',
        widget=number_input('Max KB', step='0.01', min_val='0'),
    )
    
    memorie_cache_l3_min = forms.DecimalField(
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=10,
        label='Cache L3 minim (KB)',
        widget=number_input('Min KB', step='0.01', min_val='0'),
    )
    
    memorie_cache_l3_max = forms.DecimalField(
        required=False,
        min_value=0,
        decimal_places=2,
        max_digits=10,
        label='Cache L3 maxim (KB)',
        widget=number_input('Max KB', step='0.01', min_val='0'),
    )
    
    _fieldsets = [
        (
            'Specificații Procesor',
            [
                'serie',
                'socket',
                'nucleu',
                'numar_nuclee_min',
                'numar_nuclee_max',
                'numar_threaduri_min',
                'numar_threaduri_max',
                'frecventa_min',
                'frecventa_max',
                'putere_totala_disipata_min',
                'putere_totala_disipata_max',
            ],
        ),
        (
            'Memorie Cache',
            [
                'memorie_cache_l1_min',
                'memorie_cache_l1_max',
                'memorie_cache_l2_min',
                'memorie_cache_l2_max',
                'memorie_cache_l3_min',
                'memorie_cache_l3_max',
            ],
        ),
    ]
    
    def _create_initial_fieldsets(self):
        parent_fieldsets = super()._create_initial_fieldsets()
        return parent_fieldsets + ProcesorFilterForm._fieldsets
      
    def clean_serie(self):
        return strip_whitespace(self.cleaned_data.get('serie'))
      
    def clean_socket(self):
        return strip_whitespace(self.cleaned_data.get('socket'))
      
    def clean_nucleu(self):
        return strip_whitespace(self.cleaned_data.get('nucleu'))
        
    def clean(self):
      cleaned_data = super().clean()
      
      # Numar nuclee minim nu poate fi mai mare decat numar nuclee maxim
      if not is_valid_min_max(cleaned_data.get('numar_nuclee_min'), cleaned_data.get('numar_nuclee_max')):
          self.add_error('numar_nuclee_min', 'Numărul de nuclee minim nu poate fi mai mare decât numărul de nuclee maxim.')
      # Numar thread-uri minim nu poate fi mai mare decat numar thread-uri maxim
      if not is_valid_min_max(cleaned_data.get('numar_threaduri_min'), cleaned_data.get('numar_threaduri_max')):
          self.add_error('numar_threaduri_min', 'Numărul de thread-uri minim nu poate fi mai mare decât numărul de thread-uri maxim.')
      # Frecventa minima nu poate fi mai mare decat frecventa maxima
      if not is_valid_min_max(cleaned_data.get('frecventa_min'), cleaned_data.get('frecventa_max')):
          self.add_error('frecventa_min', 'Frecvența minimă nu poate fi mai mare decât frecvența maximă.')
      # TDP minim nu poate fi mai mare decat TDP maxim
      if not is_valid_min_max(cleaned_data.get('putere_totala_disipata_min'), cleaned_data.get('putere_totala_disipata_max')):
          self.add_error('putere_totala_disipata_min', 'TDP-ul minim nu poate fi mai mare decât TDP-ul maxim.')
      # Cache L1 minim nu poate fi mai mare decat Cache L1 maxim
      if not is_valid_min_max(cleaned_data.get('memorie_cache_l1_min'), cleaned_data.get('memorie_cache_l1_max')):
          self.add_error('memorie_cache_l1_min', 'Cache-ul L1 minim nu poate fi mai mare decât Cache-ul L1 maxim.')
      # Cache L2 minim nu poate fi mai mare decat Cache L2 maxim
      if not is_valid_min_max(cleaned_data.get('memorie_cache_l2_min'), cleaned_data.get('memorie_cache_l2_max')):
          self.add_error('memorie_cache_l2_min', 'Cache-ul L2 minim nu poate fi mai mare decât Cache-ul L2 maxim.')
      # Cache L3 minim nu poate fi mai mare decat Cache L3 maxim
      if not is_valid_min_max(cleaned_data.get('memorie_cache_l3_min'), cleaned_data.get('memorie_cache_l3_max')):
          self.add_error('memorie_cache_l3_min', 'Cache-ul L3 minim nu poate fi mai mare decât Cache-ul L3 maxim.')  

      return cleaned_data
    
    def apply_filters(self, qs):
        if not self.is_valid():
            return qs
          
        qs = super().apply_filters(qs)
        
        active_filters = self.get_active_filters()
        for field_name, value in active_filters.items():
            if field_name == 'serie':
                qs = qs.filter(serie__icontains=value)
            elif field_name == 'socket':
                qs = qs.filter(socket__icontains=value)
            elif field_name == 'nucleu':
                qs = qs.filter(nucleu__icontains=value)
            elif field_name == 'numar_nuclee_min':
                qs = qs.filter(numar_nuclee__gte=value)
            elif field_name == 'numar_nuclee_max':
                qs = qs.filter(numar_nuclee__lte=value)
            elif field_name == 'numar_threaduri_min':
                qs = qs.filter(numar_threaduri__gte=value)
            elif field_name == 'numar_threaduri_max':
                qs = qs.filter(numar_threaduri__lte=value)
            elif field_name == 'frecventa_min':
                qs = qs.filter(frecventa__gte=value)
            elif field_name == 'frecventa_max':
                qs = qs.filter(frecventa__lte=value)
            elif field_name == 'putere_totala_disipata_min':
                qs = qs.filter(putere_totala_disipata__gte=value)
            elif field_name == 'putere_totala_disipata_max':
                qs = qs.filter(putere_totala_disipata__lte=value)
            
            elif field_name == 'memorie_cache_l1_min':
                qs = qs.filter(memorie_cache_l1__gte=value)
            elif field_name == 'memorie_cache_l1_max':
                qs = qs.filter(memorie_cache_l1__lte=value)
            elif field_name == 'memorie_cache_l2_min':
                qs = qs.filter(memorie_cache_l2__gte=value)
            elif field_name == 'memorie_cache_l2_max':
                qs = qs.filter(memorie_cache_l2__lte=value)
            elif field_name == 'memorie_cache_l3_min':
                qs = qs.filter(memorie_cache_l3__gte=value)
            elif field_name == 'memorie_cache_l3_max':
                qs = qs.filter(memorie_cache_l3__lte=value)

        return qs
      
    