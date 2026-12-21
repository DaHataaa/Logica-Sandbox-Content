# Logica-Sandbox Content

Общедоступный каталог контента для приложения **Logica-Sandbox**: карты, интегральные схемы и текстурпаки.

Приложение **Content Library** читает `index.json` и по кнопке скачивает выбранные файлы в локальную папку `data/`.

## Структура

```text
maps/
  <Название>.logicmap          карта
  <Название>.meta.json         описание (необязательно)
circuits/
  <Название>.logiccircuit      интегральная схема
  <Название>.meta.json         описание (необязательно)
texturepacks/
  <Название>/                  colors.json + 10 спрайтов .png
  <Название>.meta.json         описание (необязательно)
previews/
  maps/<Название>.png          превью карты (640x260)
  circuits/<Название>.png      превью схемы (640x260)
  texturepacks/<Название>.png  спрайты и цвета пака (640x260)
index.json                     генерируется автоматически
tools/build_index.py           сборка и проверка каталога
```

## Как добавить контент

1. Положите файл в нужную папку:
   - карту — `maps/Имя.logicmap`;
   - схему — `circuits/Имя.logiccircuit` (имя файла должно совпадать с названием схемы внутри JSON);
   - текстурпак — папку `texturepacks/Имя/` с `colors.json` и спрайтами `arrow.png`, `getter.png`, `bridge.png`, `peg.png`, `power.png`, `not.png`, `or.png`, `and.png`, `xor.png`, `text.png`.
2. При желании добавьте рядом `<Имя>.meta.json`:

```json
{
  "description": "Короткое описание для карточки в приложении",
  "author": "Ваше имя",
  "tags": ["тег1", "тег2"],
  "version": 1,
  "updated": "2026-12-21",
  "title": "Необязательный заголовок"
}
```

3. Пересоберите индекс:

```bash
python tools/build_index.py
```

4. Закоммитьте изменения вместе с обновлённым `index.json` и откройте Pull Request.

## Публикация из приложения

Администратор может отправлять контент прямо из Logica-Sandbox: раздел PUBLISH → ADMIN ACCESS в сайдбаре хаба, затем PUBLISH TO REPOSITORY / PUBLISH UPDATE у локальной карты, схемы или текстурпака. Понадобится fine-grained GitHub token с доступом только к этому репозиторию и правом Contents: Read and write. Приложение само добавит файлы, `<Имя>.meta.json`, превью 640x260 в `previews/` и обновит `index.json` одним коммитом.

## Проверки

`tools/build_index.py` проверяет:
- карты: заголовок `#LOGICMAP`, `size=`, `layers=`, наличие данных;
- схемы: валидный JSON, `blocks`, `width`, `height`, соответствие имени файла названию схемы;
- текстурпаки: `colors.json` с цветами `#RRGGBB` и все 10 спрайтов;
- для каждого файла считаются размер и SHA-256.

## Лицензия

Контент распространяется авторами под MIT, если в метаданных не указано иное.
