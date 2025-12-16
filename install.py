import json
import subprocess
import sys
from getpass import getpass

if len(sys.argv) < 3:
    print("Синтаксис: " + sys.argv[0] + " [путь до инвентаря] [файл с паролем become]")
    sys.exit(1)

password = getpass('Пароль для будущего пользователя student: ')
password2 = getpass('Подтвердите пароль: ')
if password != password2:
    print("Пароли не совпадают, попробуйте ещё раз")
    sys.exit(2)

print("Проверяем нагрузку на сервера...")

ret = bytes()
try:
    ret = subprocess.check_output(
        env={'ANSIBLE_LOAD_CALLBACK_PLUGINS': '1', 'ANSIBLE_CALLBACKS_ENABLED': 'json', 'ANSIBLE_STDOUT_CALLBACK': 'json'},
        args=["ansible", "-m", "setup", "-i", sys.argv[1], "servers", "-a", "filter=ansible_loadavg"])
except subprocess.CalledProcessError as e:
    print("Не удалось проверить нагруженность. Все ли сервера доступны?")
    print(e.output.decode('utf-8'))
    sys.exit(3)

j = json.loads(ret.decode('utf-8'))

servers = []
for hostname, host in j['plays'][0]['tasks'][0]['hosts'].items():
    load_1m = host['ansible_facts']['ansible_loadavg']['1m']
    servers.append((hostname, load_1m))
servers.sort(key=lambda x: x[1])

if len(servers) != 3:
    print("Укажите 3 сервера")
    sys.exit(4)

print("Менее нагруженный сервер (будет установлен Postgresql):", servers[0][0], "с нагрузкой:", servers[0][1])
print("Второй сервер (будет настроен для доступа на первый):", servers[1][0], "с нагрузкой:", servers[1][1])
print("Третий сервер (будет настроен как роутер):", servers[2][0], "с нагрузкой:", servers[2][1])

######################################

print("Развёртываем postgresql...")
ret2 = subprocess.call(
    args=["ansible-playbook", "install.yml", '--become-password-file', sys.argv[2], "-i", sys.argv[1], "--limit=" + servers[0][0], "-e", "second_srv_addr=192.168.1.3"],
    env={'POSTGRES_STUDENT_PASSWORD': password}
)

if ret2 == 0:
    print("Установка и настройка Postgresql завершена")
else:
    print("Ошибка во время установки и настройки Postgresql. Доступен ли сервер?")
    sys.exit(5)

######################################

print("Настраиваем локальную сеть на сервере postgres...")
ret3 = subprocess.call(
    args=["ansible-playbook", "network.yml", '--become-password-file', sys.argv[2], "-i", sys.argv[1], "--limit=" + servers[0][0], "-e", "ip_addr=192.168.1.2"]
)

if ret3 == 0:
    print("Настройка сети завершена")
else:
    print("Ошибка во время установки и настройки сети. Доступны ли сервера?")
    sys.exit(6)

######################################

print("Настраиваем локальную сеть на втором сервере...")
ret4 = subprocess.call(
    args=["ansible-playbook", "network.yml", '--become-password-file', sys.argv[2], "-i", sys.argv[1], "--limit=" + servers[1][0], "-e", "ip_addr=192.168.1.3"]
)

if ret4 == 0:
    print("Настройка сети завершена")
else:
    print("Ошибка во время установки и настройки сети. Доступны ли сервера?")
    sys.exit(7)

######################################

print("Настраиваем роутер...")
ret5 = subprocess.call(
    args=["ansible-playbook", "router.yml", '--become-password-file', sys.argv[2], "-i", sys.argv[1], "--limit=" + servers[2][0]]
)

if ret5 == 0:
    print("Настройка роутера завершена")
else:
    print("Ошибка во время установки и настройки роутера. Доступен ли сервер?")
    sys.exit(8)

######################################

print("Проверка доступности postgresql...")
ret6 = subprocess.call(args=["ssh", servers[1][0], "psql -h 192.168.1.2 student student -c 'SELECT 1'"])
if ret6 == 0:
    print("Соединение с БД успешно проверено")
else:
    print("Ошибка при соединении с БД")
    sys.exit(9)
