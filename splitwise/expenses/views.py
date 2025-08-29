import json
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.core.exceptions import ObjectDoesNotExist
from decimal import Decimal

from .models import User, Group
from .services import ExpenseService, BalanceService

@csrf_exempt
@require_http_methods(["POST"])
def add_expense(request, group_id):
    """
    API endpoint to add a new expense to a group.
    
    Example JSON body for EQUAL split:
    {
        "description": "Dinner",
        "amount": "90.00",
        "created_by_id": 1,
        "group_id": 1,
        "split_type": "EQUAL",
        "paid_by": [
            {"user_id": 1, "amount": "90.00"}
        ],
        "split_details": {
            "participants": [1, 2, 3]
        }
    }
    
    Example JSON body for EXACT split:
    {
        ...
        "split_type": "EXACT",
        ...
        "split_details": {
            "shares": [
                {"user_id": 1, "amount": "40.00"},
                {"user_id": 2, "amount": "30.00"},
                {"user_id": 3, "amount": "20.00"}
            ]
        }
    }
    """
    try:
        data = json.loads(request.body)
        data['group_id'] = group_id
        
        expense = ExpenseService.create_expense(data)
        
        return JsonResponse({
            'message': 'Expense created successfully', 
            'expenseId': expense.expenseId
        }, status=201)
        
    except (ObjectDoesNotExist, ValueError, KeyError) as e:
        return JsonResponse({'error': str(e)}, status=400)
    except Exception as e:
        return JsonResponse({'error': f'An unexpected error occurred: {str(e)}'}, status=500)

@require_http_methods(["GET"])
def get_group_balances(request, group_id):
    """API endpoint to get the net balance for each user in a group."""
    try:
        balances = BalanceService.get_group_balances(group_id)
        # Convert Decimal to string for JSON serialization
        for balance in balances:
            balance['balance'] = str(balance['balance'])
        return JsonResponse({"balances": balances}, status=200)
    except ObjectDoesNotExist:
        return JsonResponse({'error': f'Group with id {group_id} not found.'}, status=404)
    except Exception as e:
        return JsonResponse({'error': f'An unexpected error occurred: {str(e)}'}, status=500)

@require_http_methods(["GET"])
def settle_up(request, group_id):
    """API endpoint to get the minimal transactions to settle all debts in a group."""
    try:
        transactions = BalanceService.settle_group_balances(group_id)
        # Convert Decimal to string for JSON serialization
        for t in transactions:
            t['amount'] = str(t['amount'])
        return JsonResponse({"transactions": transactions}, status=200)
    except ObjectDoesNotExist:
        return JsonResponse({'error': f'Group with id {group_id} not found.'}, status=404)
    except Exception as e:
        return JsonResponse({'error': f'An unexpected error occurred: {str(e)}'}, status=500)

# --- Helper views for setup ---

@csrf_exempt
@require_http_methods(["POST"])
def create_user(request):
    try:
        data = json.loads(request.body)
        user = User.objects.create(name=data['name'], email=data['email'], mobileNumber=data['mobileNumber'])
        return JsonResponse({'userId': user.userId, 'name': user.name}, status=201)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)

@csrf_exempt
@require_http_methods(["POST"])
def create_group(request):
    try:
        data = json.loads(request.body)
        group = Group.objects.create(name=data['name'])
        if 'member_ids' in data:
            users = User.objects.filter(userId__in=data['member_ids'])
            group.members.set(users)
        return JsonResponse({'groupId': group.groupId, 'name': group.name}, status=201)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)
