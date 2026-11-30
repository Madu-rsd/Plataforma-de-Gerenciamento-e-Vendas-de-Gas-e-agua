// Fernando Água e Gás — interações da tela de pedidos.
// Os valores enviados são sempre recalculados e validados no servidor;
// este script apenas melhora a experiência (total na tela, campos condicionais).
(function () {
    'use strict';

    // Confirmação antes de ações destrutivas (ex.: cancelar pedido, excluir produto).
    document.addEventListener('click', function (evento) {
        var alvo = evento.target.closest('[data-confirmar]');
        if (alvo && !window.confirm(alvo.dataset.confirmar)) {
            evento.preventDefault();
        }
    });

    var formulario = document.getElementById('form-pedido');
    if (!formulario) {
        return;
    }

    var totalEl = document.getElementById('total-pedido');
    var campoPix = document.getElementById('campo-pix');
    var campoTroco = document.getElementById('campo-troco');
    var selectPagamento = document.getElementById('forma_pagamento');

    function atualizarTotal() {
        var total = 0;
        formulario.querySelectorAll('.qtd-input').forEach(function (input) {
            var preco = parseFloat(String(input.dataset.preco).replace(',', '.')) || 0;
            var qtd = parseInt(input.value, 10) || 0;
            total += preco * qtd;
        });
        totalEl.textContent = total.toFixed(2).replace('.', ',');
    }

    function alterarQuantidade(botao) {
        var input = document.getElementById(botao.dataset.alvo);
        if (!input) {
            return;
        }
        var maximo = parseInt(input.max, 10) || 100;
        var novo = (parseInt(input.value, 10) || 0) + parseInt(botao.dataset.delta, 10);
        if (novo >= 0 && novo <= maximo) {
            input.value = novo;
            atualizarTotal();
        }
    }

    function atualizarPagamento() {
        var forma = selectPagamento.value;
        campoPix.style.display = forma === 'PIX' ? 'flex' : 'none';
        campoTroco.style.display = forma === 'DINHEIRO' ? 'flex' : 'none';
    }

    function copiarPix() {
        var chave = document.getElementById('chave-pix-texto').textContent.trim();
        var avisar = function () { window.alert('Chave PIX (' + chave + ') copiada!'); };
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(chave).then(avisar);
        } else {
            var temporario = document.createElement('textarea');
            temporario.value = chave;
            document.body.appendChild(temporario);
            temporario.select();
            document.execCommand('copy');
            document.body.removeChild(temporario);
            avisar();
        }
    }

    formulario.addEventListener('click', function (evento) {
        var botaoQtd = evento.target.closest('.btn-qtd');
        if (botaoQtd) {
            alterarQuantidade(botaoQtd);
            return;
        }
        if (evento.target.closest('.btn-copiar')) {
            copiarPix();
        }
    });

    selectPagamento.addEventListener('change', atualizarPagamento);
    atualizarPagamento();
    atualizarTotal();
})();
