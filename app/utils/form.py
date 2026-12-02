from django import forms

def _build_class_attr(base_class, class_name=None):
    if class_name:
        return f'{base_class} {class_name}'
    return base_class


def text_input(placeholder='', class_name=None):
    attrs = {
        'placeholder': placeholder,
        'class': _build_class_attr('form-input form-input--text', class_name),
    }
    return forms.TextInput(attrs=attrs)


def number_input(placeholder='', step='1', min_val='0', max_val=None, class_name=None):
    attrs = {
        'placeholder': placeholder,
        'step': step,
        'class': _build_class_attr('form-input form-input--number', class_name),
    }
    if min_val is not None:
        attrs['min'] = min_val
    if max_val is not None:
        attrs['max'] = max_val
    return forms.NumberInput(attrs=attrs)


def select_input(readonly=False, class_name=None):
    attrs = {
        'class': _build_class_attr('form-input form-input--select', class_name),
    }
    if readonly:
        attrs['readonly'] = 'readonly'
    return forms.Select(attrs=attrs)


def date_input(class_name=None, min_date=None, max_date=None):
    attrs = {
        'type': 'date',
        'class': _build_class_attr('form-input form-input--date', class_name),
    }
    if min_date is not None:
        attrs['min'] = min_date
    if max_date is not None:
        attrs['max'] = max_date
    return forms.DateInput(attrs=attrs)


def checkbox_multiple_input(class_name=None):
    attrs = {
        'class': _build_class_attr('form-checkbox-group', class_name),
    }
    return forms.CheckboxSelectMultiple(attrs=attrs)


def strip_whitespace(value):
    if isinstance(value, str):
        return value.strip()
    return value
 
def validate_min_max(min_value=None, max_value=None, error_message=None):   
    if min_value is not None and max_value is not None and min_value > max_value:
        raise forms.ValidationError(error_message if error_message else f'Valoarea minima nu poate fi mai mare decat valoarea maxima.')
      
def is_valid_min_max(min_value=None, max_value=None):
    if min_value is not None and max_value is not None and min_value > max_value:
        return False
    return True