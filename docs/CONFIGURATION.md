# Configuração

Execute na raiz ou use --config DIRETÓRIO apontando para uma cópia de config. Caminhos relativos partem da pasta atual do terminal. A precedência é CLI, profiles/NOME.yaml, defaults.yaml e padrões internos. Mapas são mesclados recursivamente. Listas são substituídas. Use um diretório config-local privado para caminhos pessoais.

Exemplo para config-local/profiles/cat1-photos.yaml

```yaml
kind: photos
source: ./INBOX
destinations:
  photos: ./output/Cat1/Photos
execution:
  mode: dry-run
  rollback_enabled: true
  remove_empty_directories: false
performance:
  batch_size: 100
  metadata_workers: 2
  transfer_workers: 1
related_files:
  live_photos: true
  raw_jpeg: true
  xmp: true
  aae: true
  json: true
logs: ./logs
directory: "{YYYY}/{MM}/{YYYYMMDD}{location}"
filename: "{YYYYMMDD}_{HHmmss}_{SSS}"
```

Duplique o perfil para outros catálogos, separando entradas e destinos. Para várias entradas substitua source por sources com uma lista de caminhos. A opção --source pode ser repetida. --workers substitui metadata_workers. Para testar outro perfil use `organizeit run cat1-photos --config config-local --dry-run`.

| Perfil | Resultado padrão |
|---|---|
| photos | Imagens, Live Photos identificadas e auxiliares vinculados |
| videos | Vídeos independentes |
| documents | Outros arquivos, com nome original no final |
| universal | EXT/AAAAMM/AAAAMMDD por arquivo, sem agrupamento |
| migration | Fotos, vídeos e outros em três destinos |

Em migration defina photos, videos e documents em destinations. Em universal use universal. Os campos adicionais de template são {extension} em maiúsculas e {original} sem extensão. O programa acrescenta sequência, marcador _exif e extensão. Em datas sem hora a máscara XXXXXX evita inventar meia-noite. Hora conhecida sem fração recebe 000. Não há conversão automática de fuso.

## Localização opcional

Defina cities_csv com o caminho de um CSV UTF-8 local. Exemplo fictício apenas para testes:

```csv
country,city,lat,lon,radius_km
BR,Cidade Exemplo,0,0,2
```

Use coordenadas reais e raios adequados à sua região. O programa escolhe o centro mais próximo dentro do raio desse centro. É uma aproximação, sujeita a erros em fronteiras. Sem GPS, CSV ou correspondência, a pasta contém apenas a data. Não há consulta externa nem base mundial incluída. Um resultado possível é 2027/01/20270118_PY_Yguazu/20270118_143025_123_exif.heic.

## Diagnóstico

`organizeit history` lista os relatórios. `organizeit review --confidence low` filtra os registros planejados, inclusive simulações. Informe o perfil se logs for personalizado. validate verifica configurações básicas e origens, mas não testa permissões de gravação. Confirme no sistema que os volumes estão montados antes de copiar. Não use uma pasta de logs dentro da origem.
