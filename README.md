# Carteira

[![Install with Pinokio](https://badges.pinokio.co/install.svg)](https://pinokio.co/resolve?url=https://github.com/paverperfomance-wq/carteira)

Aplicativo local (1-clique no Pinokio) para controle financeiro pessoal em tempo real.

## O que faz

- **Despesas em tempo real**: lançamento rápido de despesas com data, descrição, categoria e valor; resumo mensal por categoria com gráfico.
- **Investimentos ao vivo**: monitore ações B3/EUA (Yahoo Finance) e criptomoedas (CoinGecko) com atualização automática a cada 30 segundos, variação 24h e total por posição.
- **Contas de banco**: registre saldos das suas contas e veja o total consolidado.
- **Devedores**: controle quem deve você, valores pendentes e marque como recebido.
- **Credores**: registre pessoas ou contas que você ainda tem a pagar (com vencimento e observação), marque como pago e veja o total a pagar.
- **Dashboard**: visão geral com totais (bancos, despesas do mês, a receber, investimentos).
- **Local e privado**: dados salvos em SQLite no seu PC (`app/data/carteira.db`), sem login e sem nuvem.

## Como usar

1. Clique em **Install** para instalar as dependências.
2. Clique em **Start** para iniciar o app.
3. Clique em **Open Web UI** para abrir o dashboard no navegador.

### Dicas
- Ações B3: use o sufixo `.SA` (ex.: `PETR4.SA`, `VALE3.SA`). Ações EUA: `AAPL`, `MSFT`, etc.
- Cripto: use o símbolo (ex.: `BTC`, `ETH`, `SOL`).
- A quantidade é opcional; se informada, o app calcula o total da posição.
- O botão **Reset** remove o ambiente Python (`app/env`) para reinstalar do zero. Seus dados ficam em `app/data/`.

## API (programática)

Base URL: `http://127.0.0.1:<porta>` (porta exibida ao iniciar).

### Saúde
```bash
curl http://127.0.0.1:PORT/api/health
```

### Despesas
```bash
# Listar (opcional: ?month=2026-12)
curl http://127.0.0.1:PORT/api/expenses?month=2026-12

# Criar
curl -X POST http://127.0.0.1:PORT/api/expenses \
  -H "Content-Type: application/json" \
  -d '{"date":"2026-12-26","description":"Mercado","category":"Alimentação","amount":150.50}'

# Resumo por categoria do mês
curl http://127.0.0.1:PORT/api/expenses/summary?month=2026-12

# Excluir
curl -X DELETE http://127.0.0.1:PORT/api/expenses/1
```

### Contas de banco
```bash
curl http://127.0.0.1:PORT/api/banks
curl -X POST http://127.0.0.1:PORT/api/banks -H "Content-Type: application/json" -d '{"name":"Nubank","balance":2500.00}'
curl -X PUT http://127.0.0.1:PORT/api/banks/1 -H "Content-Type: application/json" -d '{"name":"Nubank","balance":3000.00}'
curl -X DELETE http://127.0.0.1:PORT/api/banks/1
```

### Devedores
```bash
curl http://127.0.0.1:PORT/api/debtors
curl -X POST http://127.0.0.1:PORT/api/debtors -H "Content-Type: application/json" -d '{"name":"João","amount":200,"note":"Almoço","status":"pendente"}'
curl -X PUT http://127.0.0.1:PORT/api/debtors/1 -H "Content-Type: application/json" -d '{"name":"João","amount":200,"note":"Almoço","status":"pago"}'
curl -X DELETE http://127.0.0.1:PORT/api/debtors/1
```

### Credores (contas a pagar)
```bash
curl http://127.0.0.1:PORT/api/creditors
curl -X POST http://127.0.0.1:PORT/api/creditors -H "Content-Type: application/json" -d '{"name":"Cartão de crédito","amount":350.50,"due_date":"2026-12-30","note":"Fatura","status":"pendente"}'
curl -X PUT http://127.0.0.1:PORT/api/creditors/1 -H "Content-Type: application/json" -d '{"name":"Cartão de crédito","amount":350.50,"due_date":"2026-12-30","note":"Fatura","status":"pago"}'
curl -X DELETE http://127.0.0.1:PORT/api/creditors/1
```

### Watchlist / Cotações
```bash
# Adicionar ativo (type: "stock" ou "crypto")
curl -X POST http://127.0.0.1:PORT/api/watchlist -H "Content-Type: application/json" -d '{"type":"stock","symbol":"PETR4.SA","quantity":100}'
curl -X POST http://127.0.0.1:PORT/api/watchlist -H "Content-Type: application/json" -d '{"type":"crypto","symbol":"BTC","quantity":0.5}'

# Listar watchlist
curl http://127.0.0.1:PORT/api/watchlist

# Buscar símbolos (autocomplete de ações e cripto)
curl "http://127.0.0.1:PORT/api/search?q=PETR4"

# Cotações em tempo real
curl http://127.0.0.1:PORT/api/quotes

# Remover
curl -X DELETE http://127.0.0.1:PORT/api/watchlist/1
```

### Resumo
```bash
curl http://127.0.0.1:PORT/api/summary
```

### Exemplos JavaScript (fetch)
```js
const base = "http://127.0.0.1:PORT";

// Lançar despesa
await fetch(`${base}/api/expenses`, {
  method: "POST",
  headers: {"Content-Type":"application/json"},
  body: JSON.stringify({date:"2026-12-26", description:"Mercado", category:"Alimentação", amount:150.5})
});

// Cotações
const quotes = await fetch(`${base}/api/quotes`).then(r => r.json());
console.log(quotes);
```

### Exemplo Python
```python
import requests
base = "http://127.0.0.1:PORT"

# Lançar despesa
requests.post(f"{base}/api/expenses", json={
    "date": "2026-12-26", "description": "Mercado",
    "category": "Alimentação", "amount": 150.5
})

# Cotações em tempo real
quotes = requests.get(f"{base}/api/quotes").json()
for q in quotes:
    print(q["symbol"], q["price"], q["change"])
```

## Notas
- Cotações dependem de acesso à internet (Yahoo Finance / CoinGecko). Sem internet, o restante do app continua funcionando.
- Dados locais: `app/data/carteira.db`. Faça backup copiando esse arquivo.
- Sem autenticação; destinado a uso local no seu computador.
