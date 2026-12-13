# Razer Mouse Battery

Заряд мыши Razer в трее Windows. Работает без Synapse и прав администратора. Готовому EXE не нужен Python. Программа не использует сеть и не собирает телеметрию.

[English](README.md) · [Поддерживаемые модели мышей](#поддерживаемые-модели-мышей) · [MIT](LICENSE)

![Анимация четырёх состояний в трее. Работа от батареи, зарядка, низкий заряд и сон.](docs/tray.gif)

## Запуск

1. В разделе **Releases** скачайте **RazerMouseBattery.exe** для Windows x64. Если Windows не даёт создать временную папку, скачайте **RazerMouseBattery-folder-x64.zip** и распакуйте целиком.
2. Запустите EXE. Windows может поместить иконку под стрелку скрытых значков. Её можно перетащить на панель задач.
3. Наведите курсор, чтобы увидеть модель и способ подключения. Левый клик обновляет заряд, правый открывает меню уведомлений и выхода.

Опрос идёт раз в минуту. Предупреждения появляются при 20% и 10%, повторно включаются после восстановления до 25%. При подтверждённой зарядке предупреждений нет. Значок **?** означает сон или потерю связи. Подсказка хранит последний процент и время чтения до выхода из программы.

## Поддерживаемые модели мышей

В приложении есть профили чтения заряда для **41 модели и версии мышей Razer**.

| Линейка | Модели |
|---|---|
| Atheris | Atheris |
| Basilisk | Basilisk Mobile, Basilisk Ultimate, Basilisk V3 Pro, Basilisk V3 Pro 35K, Basilisk V3 Pro 35K Phantom Green Edition, Basilisk V3 X HyperSpeed, Basilisk V4 Pro, Basilisk X HyperSpeed |
| Cobra | Cobra HyperSpeed, Cobra Pro |
| DeathAdder | DeathAdder V2 Pro, DeathAdder V2 X HyperSpeed, DeathAdder V3 HyperSpeed, DeathAdder V3 Pro, DeathAdder V4 Pro |
| Lancehead | Lancehead, Lancehead Wireless |
| Mamba | Mamba 2012, Mamba Chroma, Mamba Wireless |
| Naga | Naga Epic, Naga Epic Chroma, Naga Pro, Naga V2 HyperSpeed, Naga V2 Pro, Naga V3 Pro |
| Orochi | Orochi V2, Orochi V2 (2026) |
| Ouroboros | Ouroboros |
| Pro Click | Pro Click, Pro Click Mini, Pro Click V2, Pro Click V2 Vertical Edition |
| Viper | Viper Mini SE, Viper Ultimate, Viper V2 Pro, Viper V3 HyperSpeed, Viper V3 Pro, Viper V3 Pro SE, Viper V4 Pro |

**Проверено на реальной мыши** · DeathAdder V3 Pro по USB. Остальные профили проверены на тестовых HID-ответах. Для Bluetooth Windows должна сообщать заряд мыши.

**Аксессуары с отдельными профилями** · HyperPolling Wireless Dongle и Mouse Dock Pro.

Способы подключения, идентификаторы устройств и доступность статуса зарядки указаны в [таблице совместимости](docs/compatibility.md).

Для разных моделей отображаются отдельные иконки. Две одинаковые модели делят одну иконку. Если одна модель отвечает и по кабелю, и через приёмник, приоритет у кабеля. Некоторые модели передают только процент. Проводные мыши без аккумулятора пропускаются.

## Параметры

```powershell
.\RazerMouseBattery.exe --once
.\RazerMouseBattery.exe --probe
.\RazerMouseBattery.exe --list
.\RazerMouseBattery.exe --interval 30 --no-alerts --lang ru
```

- `--once` выводит показания. Код выхода 0 означает, что ответила хотя бы одна мышь.
- `--probe` показывает модель, идентификатор и параметры протокола. Перед отправкой отчёта проверьте его содержимое.
- `--list` выводит каталог профилей.
- `--interval` задаёт интервал в секундах от 5 до 86400.
- `--no-alerts` отключает уведомления при запуске. Язык можно выбрать через `--lang ru` или `--lang en`.

Повторный запуск обновляет показания. Для смены параметров сначала закройте приложение. Чтобы запускать его при входе в Windows, поместите ярлык в `shell:startup`.

[Сборка из исходников](README.md#build-from-source)

Независимый проект. Названия Razer и моделей используются для обозначения совместимых устройств.
