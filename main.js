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

let myId = null;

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
    if (!texto) return false;
    const textoLower = texto.toLowerCase()
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '');
    
    const encontradas = KEYWORDS.filter(k => textoLower.includes(k));
    if (encontradas.length > 0) {
        console.log(`   🔍 Keywords encontradas: [${encontradas.join(', ')}]`);
    }
    return encontradas.length > 0;
}

client.on('ready', () => {
    myId = client.info.wid._serialized;
    console.log('\n========================================');
    console.log('✅ BOT CONECTADO Y LISTO!');
    console.log(`📱 Tu ID: ${myId}`);
    console.log('========================================\n');
    console.log('🔔 Esperando mensajes...\n');
});

client.on('message', async (msg) => {
    console.log('\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━');
    console.log('📩 NUEVO MENSAJE RECIBIDO');
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━');
    
    try {
        const chat = await msg.getChat();
        const contact = await msg.getContact();
        const esGrupo = chat.isGroup;
        const esMiMensaje = msg.fromMe;
        
        console.log(`\n📋 INFO BASICA:`);
        console.log(`   - Tipo: ${esGrupo ? '👥 GRUPO' : '💬 DM'}`);
        console.log(`   - Mensaje mio: ${esMiMensaje ? '✅ SI' : '❌ NO'}`);
        console.log(`   - De: ${contact.number || 'desconocido'}`);
        console.log(`   - Nombre: ${contact.name || contact.pushname || 'sin nombre'}`);
        console.log(`   - Mi contacto: ${contact.isMyContact ? '✅ SI' : '❌ NO'}`);
        console.log(`   - Chat ID: ${chat.id?._serialized || 'N/A'}`);
        
        if (esMiMensaje) {
            console.log(`\n⏭️ IGNORADO: Es un mensaje propio`);
            return;
        }
        
        const esMiContacto = contact.isMyContact;
        
        console.log(`\n🔎 ANALISIS DEL MENSAJE:`);
        console.log(`   - Body: "${msg.body || '(vacío)'}"`);
        console.log(`   - mentionedIds: [${(msg.mentionedIds || []).join(', ')}]`);
        console.log(`   - hasQuotedMsg: ${msg.hasQuotedMsg ? '✅ SI' : '❌ NO'}`);
        
        if (msg.mentionedIds && msg.mentionedIds.length > 0) {
            console.log(`   - Menciones: ${msg.mentionedIds.join(', ')}`);
        }
        
        let debeResponder = false;
        let razon = '';
        
        console.log(`\n🔄 EVALUANDO CONDICIONES:\n`);
        
        if (!esGrupo && !esMiContacto) {
            debeResponder = true;
            razon = 'DM de no-contacto';
            console.log(`   [1] ✅ DM de NO-CONTACTO → SI`);
        } else {
            console.log(`   [1] ❌ DM de no-contacto → NO (es contacto o es grupo)`);
        }
        
        if (!debeResponder && msg.hasQuotedMsg) {
            const quotedMsg = await msg.getQuotedMessage();
            console.log(`   [2] Mensaje citado: "${quotedMsg.body || '(vacío)'}"`);
            console.log(`   [2] Mensaje citado es mio: ${quotedMsg.fromMe ? '✅ SI' : '❌ NO'}`);
            
            if (quotedMsg.fromMe && contieneKeyword(msg.body)) {
                debeResponder = true;
                razon = 'Responde a tu mensaje con keyword';
                console.log(`   [2] ✅ Responde a tu mensaje con keyword → SI`);
            } else if (quotedMsg.fromMe) {
                console.log(`   [2] ❌ Responde a tu mensaje pero SIN keyword`);
            } else {
                console.log(`   [2] ❌ El mensaje citado NO es tuyo`);
            }
        } else if (!debeResponder) {
            console.log(`   [2] ❌ No hay mensaje citado`);
        }
        
        if (!debeResponder && esGrupo && myId) {
            const meTagearon = (msg.mentionedIds || []).includes(myId);
            console.log(`   [3] Te tagearon: ${meTagearon ? '✅ SI' : '❌ NO'}`);
            
            if (meTagearon && contieneKeyword(msg.body)) {
                debeResponder = true;
                razon = 'Te tagearon en grupo';
                console.log(`   [3] ✅ Te tagearon en grupo con keyword → SI`);
            } else if (meTagearon) {
                console.log(`   [3] ❌ Te tagearon pero SIN keyword`);
            } else {
                console.log(`   [3] ❌ No te tagearon`);
            }
        } else if (!debeResponder && esGrupo) {
            console.log(`   [3] ❌ No se puede verificar (myId no disponible)`);
        }
        
        console.log(`\n📊 RESULTADO FINAL:`);
        console.log(`   Debe responder: ${debeResponder ? '✅ SI' : '❌ NO'}`);
        if (razon) console.log(`   Razon: ${razon}`);
        
        if (debeResponder) {
            const respuesta = obtenerMensajeRespuesta();
            console.log(`\n📤 ENVIANDO RESPUESTA...`);
            await msg.reply(respuesta);
            console.log(`✅ RESPUESTA ENVIADA EXITOSAMENTE!`);
            console.log(`   Enviado a: ${contact.number || contact.name}`);
        }
        
    } catch (err) {
        console.error(`\n❌ ERROR: ${err.message}`);
        console.error(err.stack);
    }
    
    console.log('━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n');
});

client.on('qr', (qr) => {
    console.log('\n========================================');
    console.log('📱 ESCANEA EL CODIGO QR CON TU WHATSAPP');
    console.log('========================================\n');
    qrcode.generate(qr, { small: true });
    console.log('\n(Espera a que escanees el QR...)\n');
});

client.on('disconnected', (reason) => {
    console.log('\n========================================');
    console.log('❌ CONEXION PERDIDA');
    console.log('========================================');
    console.log(`Motivo: ${reason}`);
    console.log('\nPara reiniciar, ejecuta: npm start');
    console.log('========================================\n');
});

client.on('auth_failure', (msg) => {
    console.error('\n========================================');
    console.error('❌ ERROR DE AUTENTICACION');
    console.error('========================================');
    console.error(msg);
    console.error('========================================\n');
});

client.on('authenticated', () => {
    console.log('\n✅ Autenticado exitosamente!');
});

console.log('\n========================================');
console.log('🚀 INICIANDO BOT...');
console.log('========================================\n');

client.initialize();
