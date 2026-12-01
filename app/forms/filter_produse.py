from django import forms
from app.models import Produs,Categorie,Brand

def text_input(placeholder=''):
    return forms.TextInput(attrs={'class': 'filter-input', 'placeholder': placeholder})


def number_input(placeholder='', step='1', min_val='0'):
    attrs = {'class': 'filter-input', 'placeholder': placeholder, 'step': step}
    if min_val is not None:
        attrs['min'] = min_val
    return forms.NumberInput(attrs=attrs)


def select_input(readonly=False):
    attrs = {'class': 'filter-select'}
    if readonly:
        attrs['readonly'] = 'readonly'
    return forms.Select(attrs=attrs)


def date_input():
    return forms.DateInput(attrs={'class': 'filter-input', 'type': 'date'})


class ProdusFilterForm(forms.Form):
    # Inputuri de cautare
    nume = forms.CharField(
        required=False,
        label='Nume produs',
        widget=text_input('ex: ThinkPad, Ryzen...'),
    )
    descriere = forms.CharField(
        required=False,
        label='Descriere',
        widget=text_input('Cuvinte cheie în descriere'),
    )
    cod_producator = forms.CharField(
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
        label='Preț minim (RON)',
        widget=number_input('Min', step='1', min_val='0'),
    )
    pret_max = forms.IntegerField(
        required=False,
        label='Preț maxim (RON)',
        widget=number_input('Max', step='0.01', min_val='0'),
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
        label='Garanție minimă (luni)',
        widget=number_input('Min luni', step='1', min_val='0'),
    )
    durata_garantie_max = forms.IntegerField(
        required=False,
        label='Garanție maximă (luni)',
        widget=number_input('Max luni', step='1', min_val='0'),
    )
    
    def __init__(self):
      super().__init__()
      
      
  
    

    