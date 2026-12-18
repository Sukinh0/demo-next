# NextDestinos | Servidor local de hotéis

Pacote de prova de conceito (POC) do Google Hotels Scraper para consultar
dados de hospedagens. Não cria reservas, não emite cobranças e não possui
checkout. O código é baseado no repositório aberto
https://github.com/omkarcloud/google-hotels-scraper (licença MIT; ver LICENSE).
Foi recuperado da árvore Git 6a2cb2a2b0987e51a5fa84d56830a7ecdb9fa4fa.

O pacote contém os arquivos necessários ao servidor Python, a licença,
a documentação original e uma coleção Postman. Não inclui a pasta .venv,
os dados de testes (fixtures), testes originais, imagem de documentação ou
arquivos opcionais Docker. Alterações da NextDestinos: porta padrão 8002 e
bind local 127.0.0.1 (HOST pode ser configurado explicitamente).

## Executar no Windows

1. Extraia o ZIP.
2. Abra o PowerShell dentro da pasta NextDestinos-Hotel-API.
3. Confira se o Python (recomendado: 3.12) está instalado:

   ```powershell
   python --version
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe run.py
   ```

Não é necessário ativar o ambiente virtual se executar os comandos acima.
Mantenha o terminal aberto. Ctrl+C encerra o servidor.

Se a porta estiver ocupada, escolha outra temporariamente:
```powershell
$env:PORT = "8003"
.\.venv\Scripts\python.exe run.py
```

## Testes no Postman

Importe NextDestinos_Hotel_API.postman_collection.json via Import.
As variáveis da coleção já estão preenchidas. Atualize as datas para
uma hospedagem futura e o identificador do hotel conforme o resultado da busca.
Não é necessária API Key para executar o servidor local.

Primeiro teste (GET):

    http://localhost:8002/health

O resultado esperado contém status "ok" e a lista de endpoints.
Depois execute "02 - Pesquisar hotéis" para encontrar hotéis no Brasil.
Copie o ID do hotel de interesse para a variável hotel_id na coleção;
o ID inicial corresponde ao hotel de exemplo da documentação original,
não ao Branch Hotel Maresias.

Exemplos:

    GET /hotels/search?query=Branch%20Hotel%20Maresias&check_in=2027-02-10&check_out=2027-02-15&adults=2&currency=BRL&language=pt&country=BR
    GET /hotels/details?hotel={{hotel_id}}&check_in=2027-02-10&check_out=2027-02-15&adults=2&currency=BRL&language=pt&country=BR
    GET /hotels/prices?hotel={{hotel_id}}&check_in=2027-02-10&check_out=2027-02-15&adults=2&currency=BRL&language=pt&country=BR
    GET /hotels/photos?hotel={{hotel_id}}&language=pt&country=BR

## Endpoints

| Método | Caminho | Finalidade |
|---|---|---|
| GET | /health | Saúde do servidor (sem consulta externa) |
| GET | /hotels/search | Hospedagens por local ou nome |
| GET | /hotels/details | Detalhes da hospedagem |
| GET | /hotels/prices | Tarifas de fornecedores |
| GET | /hotels/photos | Fotos |
| GET | /hotels/reviews | Avaliações |
| GET | /places/autocomplete | Sugestões de lugares |
| GET | /places/price-trends | Tendências de preço |

A API usa Bottle/Cheroot, não FastAPI; portanto, não possui Swagger em /docs
por padrão. A documentação original está em README.md; para detalhes dos
parâmetros consulte google_hotels/schemas.py.

## Cuidados

Esta é uma ferramenta de scraping, não uma API oficial do Google.
O resultado depende de acesso à internet e da disponibilidade das fontes.
Preços podem mudar; confirme diretamente com a agência antes de oferecer
uma cotação definitiva. Antes de uso público/comercial, revise as condições
dos serviços de origem e os direitos de reutilização de tarifas e imagens.
Por segurança, o servidor fica limitado à máquina local por padrão e não
dispõe de autenticação. Não o exponha diretamente à internet.
