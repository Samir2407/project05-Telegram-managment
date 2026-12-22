from django import forms

from .models import Brand, Category, City


class CityForm(forms.ModelForm):
    class Meta:
        model = City
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "New city", "aria-label": "City name"}),
        }


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={"placeholder": "New category", "aria-label": "Category name"}
            ),
        }


class BrandForm(forms.ModelForm):
    class Meta:
        model = Brand
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={"placeholder": "New brand", "aria-label": "Brand name"}
            ),
        }
