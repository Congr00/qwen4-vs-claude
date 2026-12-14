steps = liczba wiadomości role=assistant w <id>.traj.json.
Wybór próby: żadna instancja nie występuje w dwóch partiach (qwen: 100 unikalnych id w preds.json, sonnet: 100), więc nie było czego wybierać – nie znalazłem żadnego retry. qwen/rest/b01 to po prostu ostatnia partia 10 różnych zadań.
Qwen: 3 instancje bez trajektorii (xarray-4094, sympy-13647, sympy-11618) – steps puste, status CalledProcessError z exit_statuses_*.yaml.
qwen_resolved / sonnet_resolved = "unknown": preds.eval.json to kopia preds.json (tylko patche), nie ma w katalogu pliku z werdyktami.
