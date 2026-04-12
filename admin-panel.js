const fs = require('fs');
const path = require('path');

const CONFIG_FILE = path.join(__dirname, 'config.json');
const COLA_FILE = path.join(__dirname, 'cola-mensajes.json');
const MEDIA_DIR = path.join(__dirname, 'media');

if (!fs.existsSync(MEDIA_DIR)) {
    fs.mkdirSync(MEDIA_DIR, { recursive: true });
}

let config = {};
let cola = { cola: [], ultimoId: 0 };
let intervaloEnvio = null;
let myId = null;

function setMyId(id) {
    myId = id;
}

function cargarConfig() {
    try {
        config = JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf8'));
    } catch {
        config = {
            adminNumber: '',
            grupos: [],
            settings: { intervaloMinutos: 30, delayEntreGrupos: 3 },
            envioAutomatico: false,
            ultimoEnvio: null
        };
        guardarConfig();
    }
    return config;
}

function guardarConfig() {
    fs.writeFileSync(CONFIG_FILE, JSON.stringify(config, null, 2));
}

function cargarCola() {
    try {
        cola = JSON.parse(fs.readFileSync(COLA_FILE, 'utf8'));
    } catch {
        cola = { cola: [], ultimoId: 0 };
        guardarCola();
    }
    return cola;
}

function guardarCola() {
    fs.writeFileSync(COLA_FILE, JSON.stringify(cola, null, 2));
}

function esAdmin(numero) {
    if (!config.adminNumber) return false;
    const num = numero.includes('@') ? numero : `${numero}@c.us`;
    const admin = config.adminNumber.includes('@') ? config.adminNumber : `${config.adminNumber}@c.us`;
    return num === admin || num.replace('@c.us', '') === admin.replace('@c.us', '');
}

function esNumeroValido(numero) {
    if (!config.adminNumber) return true;
    return esAdmin(numero);
}

async function agregarACola(tipo, contenido, nombreArchivo = null) {
    cola.ultimoId++;
    const item = {
        id: cola.ultimoId,
        tipo: tipo,
        contenido: contenido,
        nombreArchivo: nombreArchivo,
        fechaAgregado: new Date().toISOString(),
        estado: 'pendiente'
    };
    cola.cola.push(item);
    guardarCola();
    return item;
}

function obtenerCola() {
    return cola.cola.filter(item => item.estado === 'pendiente');
}

function obtenerColaCompleta() {
    return cola.cola;
}

function eliminarDeCola(id) {
    const index = cola.cola.findIndex(item => item.id === id);
    if (index !== -1) {
        const item = cola.cola[index];
        if (item.nombreArchivo && fs.existsSync(item.nombreArchivo)) {
            fs.unlinkSync(item.nombreArchivo);
        }
        cola.cola.splice(index, 1);
        guardarCola();
        return true;
    }
    return false;
}

function vaciarCola() {
    cola.cola.forEach(item => {
        if (item.nombreArchivo && fs.existsSync(item.nombreArchivo)) {
            fs.unlinkSync(item.nombreArchivo);
        }
    });
    cola.cola = [];
    cola.ultimoId = 0;
    guardarCola();
}

function obtenerSiguienteDeCola() {
    const pendientes = cola.cola.filter(item => item.estado === 'pendiente');
    if (pendientes.length === 0) return null;
    
    const siguiente = pendientes[0];
    siguiente.estado = 'enviando';
    guardarCola();
    return siguiente;
}

function marcarEnviado(id) {
    const item = cola.cola.find(item => item.id === id);
    if (item) {
        item.estado = 'enviado';
        item.fechaEnviado = new Date().toISOString();
        guardarCola();
    }
}

async function guardarMedia(media, tipo) {
    const ext = tipo === 'imagen' ? '.jpg' : tipo === 'video' ? '.mp4' : '.bin';
    const filename = `media_${Date.now()}_${cola.ultimoId + 1}${ext}`;
    const filepath = path.join(MEDIA_DIR, filename);
    
    if (media.data) {
        fs.writeFileSync(filepath, Buffer.from(media.data, 'base64'));
    }
    
    return filepath;
}

async function detectarGrupo(msg, client) {
    const chat = await msg.getChat();
    
    if (chat.isGroup) {
        return {
            esGrupo: true,
            id: chat.id._serialized,
            nombre: chat.name
        };
    }
    
    return { esGrupo: false };
}

async function agregarGrupo(grupoId, grupoNombre) {
    if (!config.grupos.find(g => g.id === grupoId)) {
        config.grupos.push({ id: grupoId, nombre: grupoNombre });
        guardarConfig();
        return true;
    }
    return false;
}

function eliminarGrupo(grupoId) {
    const index = config.grupos.findIndex(g => g.id === grupoId);
    if (index !== -1) {
        config.grupos.splice(index, 1);
        guardarConfig();
        return true;
    }
    return false;
}

function formatearFecha(isoString) {
    const fecha = new Date(isoString);
    return fecha.toLocaleDateString('es-ES', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

async function enviarAMensaje(chatId, item, client) {
    try {
        if (item.tipo === 'texto') {
            await client.sendMessage(chatId, item.contenido);
        } else if (item.tipo === 'imagen' || item.tipo === 'video') {
            const { MessageMedia } = require('whatsapp-web.js');
            const mediaData = fs.readFileSync(item.nombreArchivo);
            const base64 = mediaData.toString('base64');
            const mimeType = item.tipo === 'video' ? 'video/mp4' : 'image/jpeg';
            const media = new MessageMedia(mimeType, base64, item.nombreArchivo.split(/[\\/]/).pop());
            await client.sendMessage(chatId, media, { caption: item.contenido || '' });
        }
        return true;
    } catch (err) {
        console.error(`Error enviando a ${chatId}:`, err.message);
        return false;
    }
}

async function procesarEnvioAutomatico(client) {
    if (!config.envioAutomatico || config.grupos.length === 0) return;
    
    const siguiente = obtenerSiguienteDeCola();
    if (!siguiente) {
        console.log('📭 Cola vacia, esperando siguiente intervalo...');
        return;
    }
    
    console.log(`\n📤 ENVIANDO MENSAJE #${siguiente.id} A ${config.grupos.length} GRUPOS...`);
    
    let enviados = 0;
    let errores = 0;
    
    for (let i = 0; i < config.grupos.length; i++) {
        const grupo = config.grupos[i];
        try {
            console.log(`   Enviando a: ${grupo.nombre}...`);
            const ok = await enviarAMensaje(grupo.id, siguiente, client);
            if (ok) {
                enviados++;
            } else {
                errores++;
            }
            
            if (i < config.grupos.length - 1) {
                await new Promise(r => setTimeout(r, config.settings.delayEntreGrupos * 1000));
            }
        } catch (err) {
            console.error(`   Error con ${grupo.nombre}:`, err.message);
            errores++;
        }
    }
    
    marcarEnviado(siguiente.id);
    config.ultimoEnvio = new Date().toISOString();
    guardarConfig();
    
    console.log(`\n✅ Envio completado: ${enviados} ok, ${errores} errores`);
}

function iniciarIntervalo(client) {
    if (intervaloEnvio) {
        clearInterval(intervaloEnvio);
    }
    
    if (!config.envioAutomatico) return;
    
    console.log(`\n⏰ Intervalo de envio: cada ${config.settings.intervaloMinutos} minutos`);
    
    intervaloEnvio = setInterval(() => {
        procesarEnvioAutomatico(client);
    }, config.settings.intervaloMinutos * 60 * 1000);
}

async function mostrarAyuda(client, msg) {
    const ayuda = `🤖 *PANEL DE ADMINISTRACION*

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📋 *COMANDOS PRINCIPALES*

\`!admin help\` - Mostrar esta ayuda
\`!admin settings\` - Ver/editar configuracion
\`!admin status\` - Estado actual
\`!admin grupos\` - Ver grupos guardados
\`!admin cola\` - Ver cola de mensajes

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚡ *CONTROL DE ENVIO*

\`!admin iniciar\` - Iniciar envio automatico
\`!admin detener\` - Detener envio automatico

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📝 *OTROS*

\`!admin limpiar\` - Limpiar cola y grupos
\`!admin vaciar\` - Vaciar solo la cola

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

💡 *COMO AGREGAR CONTENIDO:*

• Reenvia un mensaje de un GRUPO → para agregar a lista de envio
• Envia una IMAGEN/TEXTO → se agrega a la cola automaticamente

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━`;

    await msg.reply(ayuda);
}

async function mostrarSettings(client, msg) {
    const gruposInfo = config.grupos.length > 0 
        ? config.grupos.map((g, i) => `${i + 1}. ${g.nombre}`).join('\n')
        : 'No hay grupos agregados';
    
    const colaPendientes = obtenerCola();
    
    const settings = `⚙️ *CONFIGURACION ACTUAL*

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⏱️ Intervalo: ${config.settings.intervaloMinutos} minutos
⏳ Delay entre grupos: ${config.settings.delayEntreGrupos} segundos
👥 Grupos activos: ${config.grupos.length}
📋 Mensajes en cola: ${colaPendientes.length}
🔄 Envio automatico: ${config.envioAutomatico ? '🟢 ACTIVO' : '🔴 DETENIDO'}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

👥 *GRUPOS:*
${gruposInfo}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

*Para cambiar ajustes, usa:*
\`!admin set intervalo [minutos]\`
\`!admin set delay [segundos]\``;

    await msg.reply(settings);
}

async function mostrarStatus(client, msg) {
    const colaPendientes = obtenerCola();
    const ultimoEnvioTexto = config.ultimoEnvio 
        ? formatearFecha(config.ultimoEnvio) 
        : 'Nunca';
    
    const gruposInfo = config.grupos.length > 0
        ? config.grupos.map(g => `• ${g.nombre}`).join('\n')
        : 'No hay grupos';

    const status = `📊 *ESTADO DEL BOT*

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🔄 Envio automatico: ${config.envioAutomatico ? '🟢 ACTIVO' : '🔴 DETENIDO'}
⏱️ Intervalo: ${config.settings.intervaloMinutos} min
⏳ Delay: ${config.settings.delayEntreGrupos} seg
📋 Cola pendiente: ${colaPendientes.length} mensajes
🕐 Ultimo envio: ${ultimoEnvioTexto}
👥 Grupos: ${config.grupos.length}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

👥 *GRUPOS CONFIGURADOS:*
${gruposInfo}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━`;

    await msg.reply(status);
}

async function mostrarGrupos(client, msg) {
    if (config.grupos.length === 0) {
        await msg.reply('👥 *No hay grupos configurados*\n\nReenvia un mensaje de un grupo para agregarlo.');
        return;
    }
    
    let gruposTexto = '👥 *GRUPOS CONFIGURADOS*\n\n';
    gruposTexto += '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n';
    
    config.grupos.forEach((g, i) => {
        gruposTexto += `${i + 1}. ${g.nombre}\n`;
        gruposTexto += `   ID: \`${g.id}\`\n\n`;
    });
    
    gruposTexto += '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n';
    gruposTexto += `Total: ${config.grupos.length} grupos\n\n`;
    gruposTexto += 'Para eliminar un grupo:\n';
    gruposTexto += '\`!admin delgrupo [numero]\`';
    
    await msg.reply(gruposTexto);
}

async function mostrarCola(client, msg, editar = false) {
    const colaCompleta = obtenerColaCompleta();
    const pendientes = colaCompleta.filter(c => c.estado === 'pendiente');
    
    if (colaCompleta.length === 0) {
        await msg.reply('📋 *COLA VACIA*\n\nEnvia imagenes o textos para agregarlos a la cola.');
        return;
    }
    
    if (!editar) {
        let texto = `📋 *COLA DE MENSAJES*\n\n`;
        texto += `━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n`;
        texto += `Total: ${colaCompleta.length} items (${pendientes.length} pendientes)\n\n`;
        
        colaCompleta.forEach((item, i) => {
            const icono = item.tipo === 'imagen' ? '📷' : item.tipo === 'video' ? '🎬' : '📝';
            const estado = item.estado === 'pendiente' ? '⏳' : item.estado === 'enviando' ? '📤' : '✅';
            texto += `${i + 1}. ${icono} ${item.tipo.toUpperCase()} ${estado}\n`;
            texto += `   Agregado: ${formatearFecha(item.fechaAgregado)}\n`;
            if (item.contenido && item.tipo === 'texto') {
                texto += `   "${item.contenido.substring(0, 50)}${item.contenido.length > 50 ? '...' : ''}"\n`;
            }
            texto += '\n';
        });
        
        texto += '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n';
        texto += '\n\`!admin cola ver\` - Ver con opciones de eliminar';
        
        await msg.reply(texto);
    } else {
        if (pendientes.length === 0) {
            await msg.reply('📋 *No hay mensajes pendientes*\n\nTodos los mensajes ya fueron enviados.');
            return;
        }
        
        let texto = `📋 *COLA DE MENSAJES*\n`;
        texto += `━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n`;
        
        pendientes.forEach((item, i) => {
            const icono = item.tipo === 'imagen' ? '📷' : item.tipo === 'video' ? '🎬' : '📝';
            texto += `\`[${item.id}]\` ${icono} ${item.tipo.toUpperCase()}\n`;
            texto += `   Agregado: ${formatearFecha(item.fechaAgregado)}\n`;
            if (item.contenido && item.tipo === 'texto') {
                texto += `   "${item.contenido.substring(0, 50)}${item.contenido.length > 50 ? '...' : ''}"\n`;
            }
            texto += '\n';
        });
        
        texto += '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n';
        texto += '\n*Eliminar un mensaje:*\n';
        texto += 'Comando: \`!admin del [id]\`\n';
        texto += 'Ejemplo: \`!admin del 1\`\n\n';
        texto += '*Vaciar toda la cola:*\n';
        texto += 'Comando: \`!admin vaciar\`';
        
        await msg.reply(texto);
    }
}

async function procesarComando(msg, args, client) {
    const comando = args[0]?.toLowerCase();
    const param = args.slice(1).join(' ');
    
    switch (comando) {
        case 'help':
            await mostrarAyuda(client, msg);
            break;
            
        case 'settings':
        case 'config':
            await mostrarSettings(client, msg);
            break;
            
        case 'status':
            await mostrarStatus(client, msg);
            break;
            
        case 'grupos':
            await mostrarGrupos(client, msg);
            break;
            
        case 'cola':
            if (param === 'ver') {
                await mostrarCola(client, msg, true);
            } else {
                await mostrarCola(client, msg, false);
            }
            break;
            
        case 'iniciar':
            if (config.grupos.length === 0) {
                await msg.reply('❌ *No hay grupos configurados*\n\nPrimero agrega grupos con: Reenvia un mensaje del grupo');
                return;
            }
            config.envioAutomatico = true;
            guardarConfig();
            iniciarIntervalo(client);
            await msg.reply(`✅ *ENVIO AUTOMATICO INICIADO*\n\nIntervalo: ${config.settings.intervaloMinutos} minutos\nGrupos: ${config.grupos.length}\nDelay entre grupos: ${config.settings.delayEntreGrupos} segundos`);
            break;
            
        case 'detener':
        case 'stop':
            config.envioAutomatico = false;
            guardarConfig();
            if (intervaloEnvio) {
                clearInterval(intervaloEnvio);
                intervaloEnvio = null;
            }
            await msg.reply('🔴 *ENVIO AUTOMATICO DETENIDO*\n\nLos mensajes seguiran en cola hasta que inicies de nuevo.');
            break;
            
        case 'set':
            const tipoSet = param.split(' ')[0]?.toLowerCase();
            const valorSet = parseInt(param.split(' ')[1]);
            
            if (tipoSet === 'intervalo' && valorSet > 0) {
                config.settings.intervaloMinutos = valorSet;
                guardarConfig();
                if (config.envioAutomatico) {
                    iniciarIntervalo(client);
                }
                await msg.reply(`✅ Intervalo actualizado a ${valorSet} minutos`);
            } else if (tipoSet === 'delay' && valorSet >= 0) {
                config.settings.delayEntreGrupos = valorSet;
                guardarConfig();
                await msg.reply(`✅ Delay actualizado a ${valorSet} segundos`);
            } else {
                await msg.reply('❌ Uso correcto:\n\`!admin set intervalo [minutos]\`\n\`!admin set delay [segundos]\`');
            }
            break;
            
        case 'del':
        case 'eliminar':
        case 'delete':
            const idDel = parseInt(param);
            if (idDel > 0) {
                if (eliminarDeCola(idDel)) {
                    await msg.reply(`✅ Mensaje #${idDel} eliminado de la cola`);
                } else {
                    await msg.reply(`❌ No se encontro el mensaje #${idDel}`);
                }
            } else {
                await msg.reply('❌ Uso: \`!admin del [id]\`');
            }
            break;
            
        case 'delgrupo':
            const numGrupo = parseInt(param);
            if (numGrupo > 0 && numGrupo <= config.grupos.length) {
                const grupoEliminado = config.grupos.splice(numGrupo - 1, 1)[0];
                guardarConfig();
                await msg.reply(`✅ Grupo "${grupoEliminado.nombre}" eliminado`);
            } else {
                await msg.reply('❌ Uso: \`!admin delgrupo [numero]\`\n\nVer numeros con: \`!admin grupos\`');
            }
            break;
            
        case 'vaciar':
            vaciarCola();
            await msg.reply('🗑️ *COLA VACIADA*\n\nTodos los mensajes han sido eliminados.');
            break;
            
        case 'limpiar':
            vaciarCola();
            config.grupos = [];
            config.envioAutomatico = false;
            guardarConfig();
            if (intervaloEnvio) {
                clearInterval(intervaloEnvio);
                intervaloEnvio = null;
            }
            await msg.reply('🧹 *TODO LIMPIADO*\n\nGrupos eliminados, cola vaciada, envio detenido.');
            break;
            
        default:
            await msg.reply(`❓ Comando no reconocido: "${comando}"\n\nUsa \`!admin help\` para ver comandos disponibles.`);
    }
}

async function manejarMensajeAdmin(msg, client) {
    const contact = await msg.getContact();
    const chat = await msg.getChat();
    const numero = contact.number;
    const chatId = chat.id._serialized;
    
    console.log(`\n🔐 PROCESANDO MENSAJE DE: ${numero}`);
    
    if (!config.adminNumber) {
        config.adminNumber = numero;
        guardarConfig();
        console.log(`\n👤 Admin configurado: ${numero}`);
        await msg.reply(`✅ *ADMIN CONFIGURADO*\n\nUsa \`!admin help\` para ver comandos disponibles.`);
    }
    
    if (!esAdmin(numero)) {
        console.log(`❌ Mensaje de no-admin ignorado: ${numero}`);
        return false;
    }
    
    const cuerpo = msg.body?.trim() || '';
    
    if (msg.hasMedia) {
        console.log(`   → Procesando imagen/media del admin`);
        try {
            const media = await msg.downloadMedia();
            const filepath = await guardarMedia(media, 'imagen');
            
            const item = await agregarACola('imagen', msg.body || '', filepath);
            const colaActual = obtenerCola();
            
            await msg.reply(`✅ *IMAGEN AGREGADA A COLA*\n\n📋 Cola: ${colaActual.length} mensajes\n📦 Posicion: #${item.id}\n\nUsa \`!admin cola\` para ver.`);
            console.log(`\n📷 Imagen agregada a cola (#${item.id})`);
            return true;
        } catch (err) {
            console.error('Error guardando imagen:', err.message);
            await msg.reply(`❌ Error al procesar imagen: ${err.message}`);
            return true;
        }
    }
    
    if (cuerpo.toLowerCase().startsWith('!admin')) {
        if (cuerpo.toLowerCase() === '!admin') {
            await mostrarAyuda(client, msg);
            return true;
        }
        
        const args = cuerpo.slice(8).split(' ').filter(a => a);
        console.log(`   → Ejecutando: !admin ${args.join(' ')}`);
        await procesarComando(msg, args, client);
        return true;
    }
    
    if (cuerpo.trim()) {
        console.log(`   → Agregando texto a cola`);
        const item = await agregarACola('texto', cuerpo, null);
        const colaActual = obtenerCola();
        
        await msg.reply(`✅ *TEXTO AGREGADO A COLA*\n\n📋 Cola: ${colaActual.length} mensajes\n📦 Posicion: #${item.id}\n\nUsa \`!admin cola\` para ver.`);
        console.log(`\n📝 Texto agregado a cola (#${item.id})`);
        return true;
    }
    
    return false;
}

async function manejarReenvioDeGrupo(msg, client) {
    const chat = await msg.getChat();
    
    if (!chat.isGroup) return false;
    
    if (!esAdmin(chat.id._serialized)) return false;
    
    const gruposInfo = config.grupos;
    const yaExiste = gruposInfo.find(g => g.id === chat.id._serialized);
    
    if (yaExiste) {
        await msg.reply(`ℹ️ Este grupo ya esta en la lista:\n"${yaExiste.nombre}"`);
        return true;
    }
    
    await msg.reply(`📢 *GRUPO DETECTADO*\n\n"${chat.name}"\n\n¿Agregar a lista de envio?\n\nResponde:\n\`1\` - Si\n\`2\` - No`);
    
    return true;
}

async function manejarAgregarImagenAdmin(msg, client) {
    if (!msg.hasMedia) return false;
    
    const contact = await msg.getContact();
    if (!esAdmin(contact.number)) return false;
    
    try {
        const media = await msg.downloadMedia();
        const filepath = await guardarMedia(media, 'imagen');
        
        const item = await agregarACola('imagen', msg.body || '', filepath);
        const colaActual = obtenerCola();
        
        await msg.reply(`✅ *IMAGEN AGREGADA A COLA*\n\n📋 Cola actual: ${colaActual.length} mensajes\n📦 Posicion: #${item.id}\n\nUsa \`!admin cola\` para ver la cola`);
        
        console.log(`\n📷 Imagen agregada a cola (#${item.id})`);
        return true;
    } catch (err) {
        console.error('Error guardando imagen:', err.message);
        return false;
    }
}

async function manejarAgregarTextoAdmin(msg, client) {
    const contact = await msg.getContact();
    if (!esAdmin(contact.number)) return false;
    
    if (!msg.body?.trim()) return false;
    
    const item = await agregarACola('texto', msg.body.trim(), null);
    const colaActual = obtenerCola();
    
    await msg.reply(`✅ *TEXTO AGREGADO A COLA*\n\n📋 Cola actual: ${colaActual.length} mensajes\n📦 Posicion: #${item.id}\n\nUsa \`!admin cola\` para ver la cola`);
    
    console.log(`\n📝 Texto agregado a cola (#${item.id}): "${msg.body.substring(0, 30)}..."`);
    return true;
}

module.exports = {
    cargarConfig,
    cargarCola,
    esAdmin,
    esNumeroValido,
    agregarACola,
    obtenerCola,
    obtenerColaCompleta,
    eliminarDeCola,
    vaciarCola,
    detectarGrupo,
    agregarGrupo,
    eliminarGrupo,
    iniciarIntervalo,
    procesarEnvioAutomatico,
    mostrarAyuda,
    manejarMensajeAdmin,
    manejarReenvioDeGrupo,
    manejarAgregarImagenAdmin,
    manejarAgregarTextoAdmin,
    formatearFecha,
    setMyId
};
