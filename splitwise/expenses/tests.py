from django.test import TestCase

# Create your tests here.
# splitwise/tests.py

from django.test import TestCase
from decimal import Decimal
from .models import User, Group
from .services import ExpenseService, BalanceService

class BalanceAndSettlementTests(TestCase):

    def setUp(self):
        # Create users
        self.u1 = User.objects.create(name='Alice', email='a@a.com', mobileNumber='1')
        self.u2 = User.objects.create(name='Bob', email='b@b.com', mobileNumber='2')
        self.u3 = User.objects.create(name='Charlie', email='c@c.com', mobileNumber='3')

        # Create a group and add users
        self.group = Group.objects.create(name='Trip to SF')
        self.group.members.add(self.u1, self.u2, self.u3)

    def test_equal_split_and_balance(self):
        # Alice pays 90 for everyone, split equally
        expense_data = {
            "group_id": self.group.groupId,
            "description": "Dinner",
            "amount": "90.00",
            "created_by_id": self.u1.userId,
            "split_type": "EQUAL",
            "paid_by": [{"user_id": self.u1.userId, "amount": "90.00"}],
            "split_details": {"participants": [self.u1.userId, self.u2.userId, self.u3.userId]}
        }
        ExpenseService.create_expense(expense_data)

        balances = BalanceService.get_group_balances(self.group.groupId)
        
        # Expected balances:
        # Alice: paid 90, owes 30 -> +60
        # Bob: paid 0, owes 30 -> -30
        # Charlie: paid 0, owes 30 -> -30
        self.assertEqual(len(balances), 3)
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u1.userId), Decimal('60.00'))
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u2.userId), Decimal('-30.00'))
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u3.userId), Decimal('-30.00'))

    def test_exact_split_and_settlement(self):
        # Bob pays 100. Alice owes 20, Bob 30, Charlie 50
        expense_data = {
            "group_id": self.group.groupId,
            "description": "Groceries",
            "amount": "100.00",
            "created_by_id": self.u2.userId,
            "split_type": "EXACT",
            "paid_by": [{"user_id": self.u2.userId, "amount": "100.00"}],
            "split_details": {
                "shares": [
                    {"user_id": self.u1.userId, "amount": "20.00"},
                    {"user_id": self.u2.userId, "amount": "30.00"},
                    {"user_id": self.u3.userId, "amount": "50.00"}
                ]
            }
        }
        ExpenseService.create_expense(expense_data)

        # Expected balances:
        # Alice: paid 0, owes 20 -> -20
        # Bob: paid 100, owes 30 -> +70
        # Charlie: paid 0, owes 50 -> -50
        balances = BalanceService.get_group_balances(self.group.groupId)
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u1.userId), Decimal('-20.00'))
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u2.userId), Decimal('70.00'))
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u3.userId), Decimal('-50.00'))

        # Test settlement
        transactions = BalanceService.settle_group_balances(self.group.groupId)
        self.assertEqual(len(transactions), 2)
        # Settlement: Charlie pays Bob 50, Alice pays Bob 20
        t1 = next(t for t in transactions if t['from_user']['id'] == self.u3.userId)
        self.assertEqual(t1['to_user']['id'], self.u2.userId)
        self.assertEqual(t1['amount'], Decimal('50.00'))

        t2 = next(t for t in transactions if t['from_user']['id'] == self.u1.userId)
        self.assertEqual(t2['to_user']['id'], self.u2.userId)
        self.assertEqual(t2['amount'], Decimal('20.00'))

    def test_percent_split(self):
        # Charlie pays 200. Alice owes 25%, Bob 35%, Charlie 40%
        expense_data = {
            "group_id": self.group.groupId,
            "description": "Tickets",
            "amount": "200.00",
            "created_by_id": self.u3.userId,
            "split_type": "PERCENT",
            "paid_by": [{"user_id": self.u3.userId, "amount": "200.00"}],
            "split_details": {
                "shares": [
                    {"user_id": self.u1.userId, "percent": "25"}, # 50
                    {"user_id": self.u2.userId, "percent": "35"}, # 70
                    {"user_id": self.u3.userId, "percent": "40"}  # 80
                ]
            }
        }
        ExpenseService.create_expense(expense_data)

        # Expected balances:
        # Alice: paid 0, owes 50 -> -50
        # Bob: paid 0, owes 70 -> -70
        # Charlie: paid 200, owes 80 -> +120
        balances = BalanceService.get_group_balances(self.group.groupId)
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u1.userId), Decimal('-50.00'))
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u2.userId), Decimal('-70.00'))
        self.assertEqual(next(b['balance'] for b in balances if b['user_id'] == self.u3.userId), Decimal('120.00'))

    def test_invalid_split(self):
        # Test exact split where sum does not match
        with self.assertRaisesRegex(ValueError, "does not match total expense amount"):
             expense_data = {
                "group_id": self.group.groupId, "description": "Fail", "amount": "100.00", "created_by_id": self.u1.userId,
                "split_type": "EXACT", "paid_by": [{"user_id": self.u1.userId, "amount": "100.00"}],
                "split_details": {"shares": [{"user_id": self.u2.userId, "amount": "50.01"}]}
            }
             ExpenseService.create_expense(expense_data)
        
        # Test percent split where sum is not 100
        with self.assertRaisesRegex(ValueError, "must be 100"):
             expense_data = {
                "group_id": self.group.groupId, "description": "Fail", "amount": "100.00", "created_by_id": self.u1.userId,
                "split_type": "PERCENT", "paid_by": [{"user_id": self.u1.userId, "amount": "100.00"}],
                "split_details": {"shares": [{"user_id": self.u2.userId, "percent": "99.9"}]}
            }
             ExpenseService.create_expense(expense_data)
