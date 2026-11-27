from django.contrib.auth.decorators import login_required
from django.shortcuts import render

# Create your views here.

@login_required
def lista_produtos(request):
    return render(request, 'produtos/lista.html')