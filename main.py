from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Sistema de Rastreamento Somerlog V2")

# Dicionário para guardar a posição atual E o histórico de coordenadas de cada motorista
motoristas_ativos = {}

class DadosLocalizacao(BaseModel):
    id_motorista: str
    nome: str
    latitude: float
    longitude: float

# Rota que recebe a localização do celular e salva no sistema
@app.post("/atualizar_localizacao")
async def actualizar_localizacao(dados: DadosLocalizacao):
    # Se o motorista ainda não existir no sistema, inicializa os dados dele
    if dados.id_motorista not in motoristas_ativos:
        motoristas_ativos[dados.id_motorista] = {
            "nome": dados.nome,
            "lat": dados.latitude,
            "lng": dados.longitude,
            "historico": []  # Lista que guardará os rastros [[lat1, lng1], [lat2, lng2]]
        }
    
    # Atualiza a posição atual em tempo real
    motoristas_ativos[dados.id_motorista]["lat"] = dados.latitude
    motoristas_ativos[dados.id_motorista]["lng"] = dados.longitude
    
    # Adiciona o novo ponto ao histórico de rastro (evitando duplicar pontos idênticos seguidos)
    novo_ponto = [dados.latitude, dados.longitude]
    historico = motoristas_ativos[dados.id_motorista]["historico"]
    if not historico or historico[-1] != novo_ponto:
        historico.append(novo_ponto)
        
    return {"status": "sucesso"}

# Rota que o mapa usa para puxar as localizações dos motoristas de 3 em 3 segundos
@app.get("/api/motoristas")
async def obter_motoristas():
    return motoristas_ativos

# 💻 PAINEL PRINCIPAL (O que você abre no computador para ver o mapa e o rastro)
@app.get("/", response_class=HTMLResponse)
async def painel_web():
    html_content = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Painel de Monitoramento - Somerlog</title>
        <meta charset="utf-8" />
        <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
        <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
        <style>
            body { margin: 0; padding: 0; font-family: Arial, sans-serif; }
            #header { background: #1a252f; color: white; padding: 15px; text-align: center; font-size: 20px; font-weight: bold; }
            #map { height: calc(100vh - 60px); width: 100%; }
        </style>
    </head>
    <body>
        <div id="header">🚚 Monitoramento de Entregadores em Tempo Real com Rastro</div>
        <div id="map"></div>
        <script>
            // Centraliza o mapa inicialmente na região do Rio / Baixada
            var map = L.map('map').setView([-22.75, -43.32], 12);
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19 }).addTo(map);
            
            var marcadores = {};
            var linhas_rastro = {}; // Guarda as linhas desenhadas no mapa
            
            async function atualizarMapa() {
                try {
                    let response = await fetch('/api/motoristas');
                    let motoristas = await response.json();
                    
                    for (let id in motoristas) {
                        let m = motoristas[id];
                        
                        // 1. Atualiza ou cria o Marcador do veículo (Caminhãozinho