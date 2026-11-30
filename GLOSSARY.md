# Markdown Viewer

Локальная читалка Markdown-файлов: показывает документ, дерево папки и оглавление, но никогда не изменяет исходные файлы.

## Language

**Document**:
Markdown-файл, открытый в читалке для отображения. Читалка никогда не изменяет Document и не предлагает его сохранить.
_Avoid_: file, note, page

**Render**:
Преобразование Markdown-источника Document в HTML для показа. Render не изменяет источник и не является его копией на диске.
_Avoid_: parse, convert, preview

**Folder root**:
Каталог, от которого строится Folder tree. При открытии одиночного Document Folder root — его родительская папка.
_Avoid_: workspace, project, root

**Folder tree**:
Панель навигации по папкам и Markdown-файлам внутри Folder root.
_Avoid_: sidebar, explorer, file manager

**Outline**:
Список заголовков текущего Document, упорядоченный по документу и служащий для перехода между разделами.
_Avoid_: TOC, table of contents, navigation tree

**Anchor**:
Идентификатор заголовка внутри Document, на который ведёт ссылка вида `#...`.
_Avoid_: bookmark, fragment

**Read-only**:
Свойство читалки: она открывает исходные файлы только на чтение, не пишет в них и не имеет средств редактирования.
_Avoid_: view mode, preview mode, locked

**Recent document**:
Ранее открытый Document, сохранённый в списке для быстрого повторного открытия.
_Avoid_: history, bookmark
