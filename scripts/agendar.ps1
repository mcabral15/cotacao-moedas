# Cria uma tarefa no Agendador de Tarefas do Windows que roda o programa
# todo dia no horário escolhido. Não precisa de administrador: a tarefa é
# criada só para o usuário atual e roda quando ele estiver conectado.
#
# Uso:   .\scripts\agendar.ps1                 (todo dia às 19h)
#        .\scripts\agendar.ps1 -Horario 08:30
#        .\scripts\agendar.ps1 -Remover        (apaga a tarefa)

param(
    [string]$Horario = "19:00",
    [switch]$Remover
)

$NomeTarefa = "Cotacao de moedas"
$Projeto = Split-Path -Parent $PSScriptRoot

if ($Remover) {
    Unregister-ScheduledTask -TaskName $NomeTarefa -Confirm:$false
    Write-Host "Tarefa '$NomeTarefa' removida."
    return
}

# Usa o Python que estiver no PATH. Se tiver mais de um, o primeiro vence.
$Python = (Get-Command python -ErrorAction Stop).Source

# Às 19h o Banco Central já publicou a cotação do dia (sai por volta das 13h).
$Acao = New-ScheduledTaskAction -Execute $Python -Argument "-m cotacao tudo" -WorkingDirectory $Projeto
$Gatilho = New-ScheduledTaskTrigger -Daily -At $Horario
# Se o computador estava desligado no horário, roda assim que ligar.
$Config = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 10)

Register-ScheduledTask -TaskName $NomeTarefa -Action $Acao -Trigger $Gatilho -Settings $Config `
    -Description "Atualiza as cotações no MySQL e gera o relatório em Excel" -Force | Out-Null

Write-Host "Tarefa '$NomeTarefa' criada: todo dia às $Horario."
Write-Host "O log de cada execução fica em $Projeto\saida\execucao.log"
