# Arquitetura

organizeit.py carrega YAML, valida caminhos, percorre as entradas e distribui lotes para leitura e transferência. attmedia.py usa ExifTool por lote, interpreta datas e agrupa os arquivos de cada pasta antes de filtrar por perfil. Isso evita separar um MOV identificado mesmo quando videos roda primeiro.

O programa prioriza DateTimeOriginal e suas frações, CreationDate, CreateDate, auxiliares XMP ou JSON compatíveis, nome, pasta imediata, criação real e modificação. Uma data completa no nome ou na pasta tem prioridade sobre uma data parcial. Guarda a fonte, fração, fuso disponível e confiança no log. O timestamp de JSON usa o fuso do sistema.

Live Photos usam ContentIdentifier ou MediaGroupUUID. RAW e JPEG usam o mesmo radical. Auxiliares usam o radical ou o nome completo. Não há leitura de outras pastas para reconstruir vínculos. Arquivos sem identificador compatível podem ser tratados separadamente.

Os destinos são reservados em série antes das transferências paralelas. Uma colisão de tamanho diferente avança o sequencial do grupo. Com tamanho igual, compara SHA-256. Conteúdo idêntico reutiliza o destino e preserva sua cópia anterior. Não há busca global, banco, hooks ou reindexação automática.

Cada cópia passa por temporário no destino, sincronização e comparação byte a byte. A publicação usa hard link ou criação exclusiva e nova verificação. O segundo caminho pode expor um arquivo parcial durante a cópia. Todos os membros são verificados antes de começar a remover originais. O JSONL registra planned, verified, done e error. Não altere arquivos em paralelo com a execução. A verificação de mudanças usa atributos do arquivo, sem garantia contra modificações que preservem esses atributos.
