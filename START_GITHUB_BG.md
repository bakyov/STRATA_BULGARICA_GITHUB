# STRATA BULGARICA — ръководство за GitHub

Не е необходим сървър, Python на компютъра или API ключ. Пакетът е за публично хранилище с GitHub Free: кодът, SQLite и публикуваните данни стават публични. Не публикувайте поверителни анализи, ключове, лични данни или материали без право на повторно публикуване. Прегледайте SOURCES_TERMS.md и съдържанието предварително. Ако трябва да се запази поверителност, не активирайте този режим.

## Инсталиране чрез GitHub Desktop
1. Разархивирайте ZIP. Изберете папката STRATA_BULGARICA_GITHUB, в която са engine, site, .github и този файл.
2. GitHub Desktop: File → Add local repository → Choose. Ако няма Git repository, използвайте предложението Create a repository (без допълнителен README, license или gitignore). Проверете папката да не е вложена двойно. Ако има промени без commit, направете Commit to main.
3. Publish repository → Name: strata-bulgarica → изключете Keep this code private само ако сте съгласни с публичността → Publish repository. Ако вече имате проект със същото име, не го презаписвайте; клонирайте го и обединете файловете или използвайте ново име.
4. Repository → View on GitHub. Settings → Pages → Build and deployment → Source: GitHub Actions. Не избирайте Deploy from a branch.
5. Settings → Secrets and variables → Actions → Variables → New repository variable. Name: STRATA_PUBLIC_OK; Value: true. Това разрешава само публичния режим. Без променливата двигателят няма да стартира. Проверете, че Actions са разрешени и настройките на организацията не блокират записите на workflow.
6. Actions → STRATA Cloud → Run workflow → main (или default branch) → mode: build → Run workflow. Отворете изпълнението и проверете engine и deploy. След успех Settings → Pages → Visit site (обичайно https://USERNAME.github.io/strata-bulgarica/).
7. Отново STRATA Cloud → Run workflow → collect. При успех в site/data/github-status.json и Живо наблюдение ще има състояние на събирането. Автоматичният график е на 17-ата минута всеки час UTC, като в 03:17 UTC е full. GitHub може да забави или пропусне изпълнения; графикът в публично неактивно хранилище може да бъде спрян след 60 дни. Не е постоянно работещ сървър.

## Операции
- build: възстановява SQLite, изгражда снимката и публикува без мрежово събиране.
- collect: ограничен цикъл (до 48 различни хоста), след това публикация.
- full: събиране и наследени изследователски цикли.
- task: entity ISO3 (UKR, BGR и др.), question публичен въпрос. Не изпращайте поверителни задачи.
- packet: job ID; изтеглете strata-analysis-packet от Artifacts в изпълнението. Дайте пакета на ChatGPT за анализ.
- import-analysis / import-knowledge: добавете проверен публичен JSON в github-inputs/, commit/push чрез Desktop, посочете само името на файла в полето file.

Преди ръчни промени в Desktop използвайте Fetch origin → Pull origin, тъй като двигателят също прави commit. Не използвайте force push. При конфликт не заменяйте SQLite с по-стара версия. Необходими са периодична проверка на Actions и размерите: SQLite е ограничена до 40 MiB в този пакет; при достигане е нужна миграция. GitHub запазва историческите версии и може да се натрупа значителен размер.

## Условия за експлоатация
Начален SQLite: 386 записа за документи и 990 записа за източници със статус pending. Това не е мрежово потвърдено покритие. Не е провеждан реален GitHub Actions/Pages deployment в този акаунт. Платеният AI е изключен; Plus анализите се обменят ръчно чрез пакетите. Автоматичният цикъл извлича предимно метаданни, не гарантира пълни текстове или нови проверени оценки. Системата не е предназначена за чувствителни задания в публичен режим.
