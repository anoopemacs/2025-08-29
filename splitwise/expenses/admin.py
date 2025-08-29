from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Expense

class ExpenseAdmin(UserAdmin):
    model = Expense

admin.site.register(Expense, ExpenseAdmin)
