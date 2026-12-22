from django import forms

from .models import Brand, Category, City, Product, Store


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


class StoreForm(forms.ModelForm):
    class Meta:
        model = Store
        fields = ["name", "city", "address", "map_url", "opening_date", "is_active", "is_new"]
        widgets = {
            "opening_date": forms.DateInput(attrs={"type": "date"}),
        }


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "category", "brand", "size", "unit", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }
