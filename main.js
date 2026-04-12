const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');
const fs = require('fs');

const KEYWORDS = [
    'precio', 'precios', 'info', 'cuanto', 'cuesta', 'cuanto cuesta',
    'vale', 'cuanto vale', 'interesa', 'disponibilidad', 'tienes',
    'hay', 'quisiera', 'quiero', 'me interesa', 'me puedes decir',
    'cual', 'que precio', 'que cuesta', 'dime', 'necesito',
    'hola', 'buenas', 'saludos', 'test', 'help', 'ayuda'
];

const client = new Client({
    authStrategy: new LocalAuth(),
    puppeteer: {
        args: ['--no-sandbox', '--disable-setuid-sandbox']
    }
});

function obtenerMensajeRespuesta() {
    try {
        return fs.readFileSync('respuesta.txt', 'utf8');
    } catch (err) {
        return 'Gracias por escribirme. Te respondo enseguida.';
    }
}

function contieneKeyword(texto) {
    const textoLower = texto.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    return KEYWORDS.some(keyword => textoLower.includes(keyword));
}

function esMensajeParaMi(msg) {
    const miId = client.info?.wid?._serialized;
    if (!miId) return false;
    const menciones = msg.mentionedIds || [];
    return menciones.includes(miId);
}

client.on('ready', () => {
    console.log('✅ Bot conectado y listo!');
    console.log('📱 Esperando mensajes...');
});

client.on('message', async (msg) => {
    try {
        const chat = await msg.getChat();
        const contact = await msg.getContact();
        const esGrupo = chat.isGroup;
        const esMiMensaje = msg.fromMe;
        
        if (esMiMensaje) return;
        
        const esMiContacto = contact.isMyContact;
        
        let debeResponder = false;
        let razon = '';
        
        if (!esGrupo && !esMiContacto) {
            debeResponder = true;
            razon = 'DM de no-contacto';
        }
        
        else if (msg.hasQuotedMsg) {
            const quotedMsg = await msg.getQuotedMessage();
            if (quotedMsg.fromMe && contieneKeyword(msg.body)) {
                debeResponder = true;
                razon = 'Responde a mensaje tuyo con keyword';
            }
        }
        
        else if (esGrupo && esMensajeParaMi(msg)) {
            if (contieneKeyword(msg.body)) {
                debeResponder = true;
                razon = 'Te tagearon en grupo con keyword';
            }
        }
        
        if (debeResponder) {
            const respuesta = obtenerMensajeRespuesta();
            await msg.reply(respuesta);
            console.log(`📩 Respuesta enviada a ${contact.number || contact.name} (${razon})`);
        }
        
    } catch (err) {
        console.error('Error procesando mensaje:', err.message);
    }
});

client.on('qr', (qr) => {
    console.log('\n📱 Escanea el codigo QR con tu WhatsApp:\n');
    qrcode.generate(qr, { small: true });
});

client.on('disconnected', (reason) => {
    console.log('❌ Conexion perdida. Motivo:', reason);
    console.log('🔄 Reiniciando en 5 segundos...');
    setTimeout(() => client.initialize(), 5000);
});

client.on('auth_failure', (msg) => {
    console.error('❌ Error de autenticacion:', msg);
});

client.initialize();
