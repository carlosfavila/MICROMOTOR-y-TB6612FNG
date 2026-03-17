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

ENC_A = 17    # Amarillo - ajusta a tu pin BCM
ENC_B = 27    # Verde    - ajusta a tu pin BCM

# --- Umbral confirmado por tus datos reales ---
PULSOS_POR_VUELTA_MOTOR = 7
REDUCCION = 210
PULSOS_POR_VUELTA_SALIDA = PULSOS_POR_VUELTA_MOTOR * REDUCCION  # 1470

pulsos = 0
acumulado = 0
vueltas = 0

def cb_a(chip, gpio, level, tick):
    global pulsos
    if level == 1:
        pulsos += 1

def main():
    global pulsos, acumulado, vueltas

    h = lgpio.gpiochip_open(CHIP)
    lgpio.gpio_claim_input(h, ENC_A, lgpio.SET_PULL_UP)
    lgpio.gpio_claim_input(h, ENC_B, lgpio.SET_PULL_UP)
    lgpio.gpio_claim_alert(h, ENC_A, lgpio.RISING_EDGE)
    cb = lgpio.callback(h, ENC_A, lgpio.RISING_EDGE, cb_a)

    print(f"Umbral: {PULSOS_POR_VUELTA_SALIDA} pulsos/vuelta de salida")
    print("Girando el motor... (Ctrl+C para salir)\n")

    try:
        while True:
            p = pulsos

            while (p - acumulado) >= PULSOS_POR_VUELTA_SALIDA:
                acumulado += PULSOS_POR_VUELTA_SALIDA
                vueltas += 1
                print(f">> ¡Vuelta #{vueltas} completada!  (pulsos acumulados: {p})")

            time.sleep(0.01)

    except KeyboardInterrupt:
        print(f"\nFinalizado. Vueltas totales: {vueltas} | Pulsos totales: {pulsos}")
    finally:
        cb.cancel()
        lgpio.gpiochip_close(h)

if __name__ == "__main__":
    main()