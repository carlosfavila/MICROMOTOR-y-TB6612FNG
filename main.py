import lgpio
import time
import subprocess

# --- Auto-detecta el gpiochip de RPi 5 (pinctrl-rp1) ---
def find_rpi5_chip():
    try:
        result = subprocess.check_output("gpiodetect", text=True)
        for line in result.splitlines():
            if "pinctrl-rp1" in line or "rp1" in line.lower():
                chip_num = int(line.split("gpiochip")[1].split()[0])
                print(f"[INFO] Usando gpiochip{chip_num} ({line.strip()})")
                return chip_num
    except Exception:
        pass
    print("[WARN] No se encontró pinctrl-rp1, usando chip 4 por defecto")
    return 4

CHIP = find_rpi5_chip()

# --- Pines encoder (igual que test.py) ---
ENC_A = 17   # Amarillo
ENC_B = 27   # Verde

# --- Pines puente H TB6612FNG (ajusta a tus pines BCM) ---
STANDBY = 22   # STBY: HIGH = activo, LOW = motor desactivado
AIN1 = 23      # Control dirección
AIN2 = 24      # Control dirección

# --- Parámetros del motor (igual que test.py) ---
PULSOS_POR_VUELTA_MOTOR = 7
REDUCCION = 210
PULSOS_POR_VUELTA_SALIDA = PULSOS_POR_VUELTA_MOTOR * REDUCCION  # 1470

VUELTAS_GRIPPER = 50

# Variables para el callback del encoder
_pulsos = 0


def _cb_encoder(chip, gpio, level, tick):
    global _pulsos
    if level == 1:
        _pulsos += 1


def _configurar_motor(h, direccion_abrir):
    """Activa el puente H y fija AIN1/AIN2 para abrir (True) o cerrar (False)."""
    lgpio.gpio_write(h, STANDBY, 1)  # Activar puente H
    if direccion_abrir:
        lgpio.gpio_write(h, AIN1, 1)
        lgpio.gpio_write(h, AIN2, 0)
    else:
        lgpio.gpio_write(h, AIN1, 0)
        lgpio.gpio_write(h, AIN2, 1)


def _parar_motor(h):
    """Desactiva el puente H (STANDBY LOW)."""
    lgpio.gpio_write(h, STANDBY, 0)


def mover_gripper(abrir: bool) -> None:
    """
    Abre o cierra el gripper según `abrir` (True = abrir, False = cerrar).
    Cuenta 50 vueltas con el encoder y al terminar desactiva el motor con STANDBY.
    """
    global _pulsos

    h = lgpio.gpiochip_open(CHIP)

    # Encoder: entradas y alert en ENC_A
    lgpio.gpio_claim_input(h, ENC_A, lgpio.SET_PULL_UP)
    lgpio.gpio_claim_input(h, ENC_B, lgpio.SET_PULL_UP)
    lgpio.gpio_claim_alert(h, ENC_A, lgpio.RISING_EDGE)
    cb = lgpio.callback(h, ENC_A, lgpio.RISING_EDGE, _cb_encoder)

    # Salidas puente H
    lgpio.gpio_claim_output(h, STANDBY, 0)  # Inicio en standby (motor off)
    lgpio.gpio_claim_output(h, AIN1, 0)
    lgpio.gpio_claim_output(h, AIN2, 0)

    _pulsos = 0
    acumulado = 0
    vueltas_completadas = 0
    objetivo = VUELTAS_GRIPPER * PULSOS_POR_VUELTA_SALIDA
    accion = "abrir" if abrir else "cerrar"

    print(f"[Gripper] Iniciando acción: {accion} ({VUELTAS_GRIPPER} vueltas)")
    _configurar_motor(h, abrir)

    try:
        while acumulado < objetivo:
            p = _pulsos
            while (p - acumulado) >= PULSOS_POR_VUELTA_SALIDA and acumulado < objetivo:
                acumulado += PULSOS_POR_VUELTA_SALIDA
                vueltas_completadas += 1
                print(f"  >> Vuelta {vueltas_completadas}/{VUELTAS_GRIPPER}")
            time.sleep(0.01)
    finally:
        _parar_motor(h)
        print(f"[Gripper] Listo. Vueltas: {vueltas_completadas}. STANDBY desactivado.")
        cb.cancel()
        lgpio.gpiochip_close(h)


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        abrir = sys.argv[1].lower() in ("1", "true", "abrir", "open")
    else:
        abrir = True  # Por defecto: abrir
    mover_gripper(abrir)
