# Estado da entrega 2.0

A especificação registra as decisões e as propostas originais. Os guias descrevem o comportamento implementado. Validação em Linux, Python 3.12 e ExifTool 13.69 com 23 testes automatizados. A instalação em ambiente virtual e a CLI foram verificadas.

## Limites e próximos testes

- macOS, SMB físico, acervo de um milhão de arquivos e Live Photos reais aguardam homologação. A suíte simula a falta de suporte a hard links.
- O agrupamento usa memória proporcional à maior pasta. Em simulação, as reservas de caminho crescem com o lote total. O progresso informa quantidade e taxa, sem estimativa de conclusão.
- Localização depende de CSV fornecido localmente. A busca por centro é aproximada. Nenhum catálogo é acessado.
- O log guarda a fonte escolhida e o caminho antigo. Comparação automática de divergências entre todas as datas candidatas permanece pendente.
- A reversão lê o relatório em memória e atua em operações concluídas. Falhas parciais exigem inspeção.
