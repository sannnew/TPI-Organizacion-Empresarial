import logging
import pandas as pd
from telegram import Update, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler,
)

# Configuración de logs para ver movimientos en la consola
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)

# 1. DEFINICIÓN DE LA MÁQUINA DE ESTADOS (Exigencia del TP)
ESPERANDO_DNI, ESPERANDO_DIAS = range(2)

EXCEL_FILE = "empleados.xlsx"

# Funciones de persistencia de datos (Excel)
def leer_base_datos():
    return pd.read_excel(EXCEL_FILE, dtype={'DNI': str})

def guardar_base_datos(df):
    df.to_excel(EXCEL_FILE, index=False)

# ---- COMANDO /start ----
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "¡Hola! Soy el asistente virtual de Recursos Humanos. 🤖\n"
        "Para iniciar tu trámite de licencias, por favor usa el comando /vacaciones"
    )

# ---- INICIO DEL FLUJO /vacaciones (Tarea de Usuario en BPMN) ----
async def iniciar_vacaciones(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        "Bienvenido al sistema de gestión de vacaciones. 📅\n"
        "Por favor, ingresa tu DNI (solo números):"
    )
    return ESPERANDO_DNI  # El bot cambia al Estado 1

# ---- ESTADO 1: PROCESAR DNI (Validación y Consulta) ----
async def procesar_dni(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    dni_ingresado = update.message.text.strip()
    
    # CAMINO INFELIZ: Validación de tipo de dato (Error de entrada)
    if not dni_ingresado.isdigit():
        await update.message.reply_text("❌ Error: El DNI debe contener solo números. Por favor, intenta de nuevo:")
        return ESPERANDO_DNI # Se queda en el mismo estado esperando un dato correcto

    df = leer_base_datos()
    empleado = df[df['DNI'] == dni_ingresado]

    # CAMINO INFELIZ: Validación de Regla de Negocio (El DNI no existe en los registros)
    if empleado.empty:
        await update.message.reply_text("❌ El DNI ingresado no corresponde a ningún empleado registrado. Intenta de nuevo:")
        return ESPERANDO_DNI

    # Guardar temporalmente los datos en la memoria de la sesión del usuario
    context.user_data['dni'] = dni_ingresado
    context.user_data['nombre'] = empleado.iloc[0]['Nombre']
    context.user_data['dias_disponibles'] = int(empleado.iloc[0]['Dias_Disponibles'])

    await update.message.reply_text(
        f"✅ Identidad confirmada. Hola {context.user_data['nombre']}.\n"
        f"Dispones de {context.user_data['dias_disponibles']} días de vacaciones.\n\n"
        "¿Cuántos días deseas solicitar?"
    )
    return ESPERANDO_DIAS  # Avanza al Estado 2

# ---- ESTADO 2: PROCESAR DÍAS Y COMPUERTA LÓGICA (Gateway) ----
async def procesar_dias(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    dias_texto = update.message.text.strip()

    # CAMINO INFELIZ: Validación de que sea un número entero
    if not dias_texto.isdigit():
        await update.message.reply_text("❌ Por favor, introduce una cantidad numérica válida (números enteros):")
        return ESPERANDO_DIAS

    dias_solicitados = int(dias_texto)
    dias_disponibles = context.user_data['dias_disponibles']
    dni = context.user_data['dni']

    if dias_solicitados <= 0:
        await update.message.reply_text("❌ La cantidad de días debe ser mayor a 0. Intenta de nuevo:")
        return ESPERANDO_DIAS

    # COMPUERTA LÓGICA / DECISIÓN DE NEGOCIO (Equivalente al Rombo del BPMN)
    if dias_solicitados <= dias_disponibles:
        # CAMINO FELIZ: Modificación y actualización de saldo en el Excel
        df = leer_base_datos()
        df.loc[df['DNI'] == dni, 'Dias_Disponibles'] = dias_disponibles - dias_solicitados
        guardar_base_datos(df)

        nuevo_saldo = dias_disponibles - dias_solicitados
        await update.message.reply_text(
            f"🎉 ¡SOLICITUD APROBADA! 🎉\n\n"
            f"Se han reservado exitosamente tus {dias_solicitados} días.\n"
            f"Tu nuevo saldo disponible es: {nuevo_saldo} días.\n"
            "El proceso ha finalizado correctamente. ¡Que disfrutes tu descanso!"
        )
    else:
        # CAMINO INFELIZ: Error por saldo insuficiente
        await update.message.reply_text(
            f"🚫 SOLICITUD RECHAZADA 🚫\n\n"
            f"No posees saldo suficiente. Solicitaste {dias_solicitados} días "
            f"pero tu saldo actual es de solo {dias_disponibles} días.\n"
            f"para continuar ingrese el comando /vacaciones"
        )

    return ConversationHandler.END  # Finaliza el ciclo de la máquina de estados

# ---- CONTROL DE CANCELACIÓN ----
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text('Proceso interrumpido. ¡Hasta luego!', reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

# ---- FUNCIÓN PRINCIPAL ----
def main():
    # REEMPLAZA ESTA CADENA POR TU TOKEN REAL OBTENIDO DE BOTFATHER
    TOKEN = "8878924479:AAEBnBKvOsgOeQ-Xxx1ND6YRkZ96kmEpeig"

    app = Application.builder().token(TOKEN).build()

    # Configuración de los controladores de la máquina de estados
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("vacaciones", iniciar_vacaciones)],
        states={
            ESPERANDO_DNI: [MessageHandler(filters.TEXT & ~filters.COMMAND, procesar_dni)],
            ESPERANDO_DIAS: [MessageHandler(filters.TEXT & ~filters.COMMAND, procesar_dias)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(conv_handler)

    print("🤖 El bot de la UTN está corriendo... Presioná Ctrl+C en la terminal para apagarlo.")
    app.run_polling()

if __name__ == '__main__':
    main()