# splitwise/models.py

from django.db import models
from decimal import Decimal

class User(models.Model):
    userId = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    mobileNumber = models.CharField(max_length=20)

    def __str__(self):
        return f"{self.name} (ID: {self.userId})"

class Group(models.Model):
    groupId = models.AutoField(primary_key=True)
    name = models.CharField(max_length=255)
    members = models.ManyToManyField(User, related_name='groups')

    def __str__(self):
        return f"{self.name} (ID: {self.groupId})"

class Expense(models.Model):
    class SplitType(models.TextChoices):
        EQUAL = 'EQUAL', 'Equal'
        EXACT = 'EXACT', 'Exact'
        PERCENT = 'PERCENT', 'Percent'

    expenseId = models.AutoField(primary_key=True)
    desc = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    createdById = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_expenses')
    groupId = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='expenses')
    createdAt = models.DateTimeField(auto_now_add=True)
    split_type = models.CharField(max_length=10, choices=SplitType.choices, default=SplitType.EQUAL)

    def __str__(self):
        return f"'{self.desc}' in '{self.groupId.name}' (ID: {self.expenseId})"

class ExpensePaidBy(models.Model):
    # Using Django conventions would be 'user' and 'expense', but sticking to user's provided names.
    userId = models.ForeignKey(User, on_delete=models.CASCADE)
    expenseId = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name='paid_by')
    amount = models.DecimalField(max_digits=15, decimal_places=2)

    class Meta:
        unique_together = (('userId', 'expenseId'),)

class ExpenseOwedBy(models.Model):
    userId = models.ForeignKey(User, on_delete=models.CASCADE)
    expenseId = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name='owed_by')
    amount = models.DecimalField(max_digits=15, decimal_places=2)

    class Meta:
        unique_together = (('userId', 'expenseId'),)
