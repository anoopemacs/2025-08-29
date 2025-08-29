"""
This file contains the core business logic for creating expenses, calculating splits, and settling balances. 
"""
# splitwise/services.py

from django.db import transaction
from django.db.models import Sum
from decimal import Decimal, ROUND_HALF_UP
from .models import User, Group, Expense, ExpensePaidBy, ExpenseOwedBy

class ExpenseService:
    """
    Service layer for handling expense creation and split logic.
    """

    @staticmethod
    def _validate_and_get_users(group, user_ids):
        """Validates that all provided user IDs are members of the group."""
        users = group.members.filter(userId__in=user_ids)
        if len(users) != len(set(user_ids)):
            raise ValueError("One or more users are not part of this group.")
        return {user.userId: user for user in users}

    @staticmethod
    def _calculate_owed_amounts(split_type, total_amount, split_details, participant_ids):
        """Calculates the amount each participant owes based on the split type."""
        owed_amounts = {}
        total_amount = Decimal(total_amount)

        if split_type == Expense.SplitType.EQUAL:
            num_participants = len(participant_ids)
            if num_participants == 0:
                raise ValueError("EQUAL split requires at least one participant.")
            share = (total_amount / num_participants).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            for user_id in participant_ids:
                owed_amounts[user_id] = share
            
            # Distribute remainder to the first participant to ensure total sum is correct
            remainder = total_amount - (share * num_participants)
            if remainder != 0:
                owed_amounts[participant_ids[0]] += remainder

        elif split_type == Expense.SplitType.EXACT:
            split_sum = sum(Decimal(item['amount']) for item in split_details)
            if split_sum != total_amount:
                raise ValueError(f"Sum of exact amounts ({split_sum}) does not match total expense amount ({total_amount}).")
            for item in split_details:
                owed_amounts[item['user_id']] = Decimal(item['amount'])

        elif split_type == Expense.SplitType.PERCENT:
            total_percent = sum(Decimal(item['percent']) for item in split_details)
            if total_percent != 100:
                raise ValueError(f"Sum of percentages ({total_percent}) must be 100.")
            for item in split_details:
                owed_amounts[item['user_id']] = (total_amount * (Decimal(item['percent']) / 100)).quantize(Decimal('0.01'))

        else:
            raise ValueError("Invalid split type specified.")

        return owed_amounts

    @staticmethod
    @transaction.atomic
    def create_expense(data):
        group = Group.objects.get(groupId=data['group_id'])
        created_by = User.objects.get(userId=data['created_by_id'])
        total_amount = Decimal(data['amount'])
        
        # Validate that total paid amount matches expense amount
        paid_sum = sum(Decimal(p['amount']) for p in data['paid_by'])
        if paid_sum != total_amount:
            raise ValueError(f"Sum of paid amounts ({paid_sum}) does not match total expense amount ({total_amount}).")
            
        # Get participant IDs from split details
        if data['split_type'] == Expense.SplitType.EQUAL:
            participant_ids = data['split_details']['participants']
        else:
            participant_ids = [item['user_id'] for item in data['split_details']['shares']]
        
        all_user_ids = set([p['user_id'] for p in data['paid_by']] + participant_ids + [created_by.userId])
        users_map = ExpenseService._validate_and_get_users(group, list(all_user_ids))

        # Create Expense
        expense = Expense.objects.create(
            groupId=group,
            createdById=created_by,
            desc=data['description'],
            amount=total_amount,
            split_type=data['split_type']
        )

        # Create ExpensePaidBy records
        for p in data['paid_by']:
            ExpensePaidBy.objects.create(
                expenseId=expense,
                userId=users_map[p['user_id']],
                amount=Decimal(p['amount'])
            )

        # Calculate and create ExpenseOwedBy records
        owed_amounts = ExpenseService._calculate_owed_amounts(
            data['split_type'], 
            total_amount, 
            data['split_details'].get('shares', []), 
            participant_ids
        )
        
        for user_id, owed_amount in owed_amounts.items():
            ExpenseOwedBy.objects.create(
                expenseId=expense,
                userId=users_map[user_id],
                amount=owed_amount
            )
        
        return expense

class BalanceService:
    """
    Service layer for calculating and settling group balances.
    """
    @staticmethod
    def get_group_balances(group_id):
        group = Group.objects.get(groupId=group_id)
        members = group.members.all()
        balances = {member.userId: Decimal('0.00') for member in members}

        # Calculate total paid by each member in the group
        paid_totals = ExpensePaidBy.objects.filter(expenseId__groupId=group).values('userId').annotate(total_paid=Sum('amount'))
        for item in paid_totals:
            balances[item['userId']] += item['total_paid']

        # Calculate total owed by each member in the group
        owed_totals = ExpenseOwedBy.objects.filter(expenseId__groupId=group).values('userId').annotate(total_owed=Sum('amount'))
        for item in owed_totals:
            balances[item['userId']] -= item['total_owed']

        # Format output
        result = []
        for user in members:
            result.append({
                "user_id": user.userId,
                "name": user.name,
                "balance": balances[user.userId]
            })

        return result

    @staticmethod
    def settle_group_balances(group_id):
        balances_data = BalanceService.get_group_balances(group_id)
        
        creditors = sorted([b for b in balances_data if b['balance'] > 0], key=lambda x: x['balance'])
        debtors = sorted([b for b in balances_data if b['balance'] < 0], key=lambda x: x['balance'], reverse=True)

        transactions = []
        
        while creditors and debtors:
            creditor = creditors[-1]
            debtor = debtors[-1]

            amount_to_settle = min(creditor['balance'], abs(debtor['balance']))
            
            transactions.append({
                "from_user": {"id": debtor['user_id'], "name": debtor['name']},
                "to_user": {"id": creditor['user_id'], "name": creditor['name']},
                "amount": amount_to_settle
            })

            creditor['balance'] -= amount_to_settle
            debtor['balance'] += amount_to_settle
            
            if creditor['balance'].is_zero():
                creditors.pop()
            
            if debtor['balance'].is_zero():
                debtors.pop()
                
        return transactions
