# Diagramas de referencia

La primera figura representa el diseño de componentes. El temporizador y el medio de copia son previsiones de continuidad pendientes de validación. La segunda figura propone una red física. La tercera relaciona las vistas previstas por cargo. Los permisos vigentes se consultan en las [rutas de Laravel](../../backend/routes/web.php) y sus controladores.

## Componentes y continuidad prevista

```mermaid
flowchart LR
    B["Navegadores de los cinco cargos"]
    subgraph H["Una computadora local · AlmaLinux"]
        subgraph D["Docker Compose"]
            N["Nginx y React compilado"]
            L["Laravel · PHP-FPM"]
            R["Laravel Reverb"]
            M[("MySQL 8.4 · InnoDB")]
            N -->|"FastCGI 9000"| L
            N <-->|"WebSocket 8080"| R
            L -->|"Publicación tras confirmar"| R
            L <-->|"PDO 3306"| M
        end
        F["Fotos y sesiones locales"]
        T["Temporizador de respaldo"]
        L --> F
        T -->|"Cliente de copia local"| M
    end
    B <-->|"HTTPS y WSS 443"| N
    T --> V["Medio local independiente cifrado"]
```

## Topología física propuesta

```mermaid
flowchart TB
    A["Administrador · computadora"] --> S["Switch de la red operativa"]
    C["Caja · computadora táctil"] --> S
    K["Cocina · pantalla exclusiva"] --> S
    G["Gerente · computadora o celular"] --> W["Wi-Fi del personal"]
    M["Atención · tablets"] --> W
    W --> S
    S --> D["Router local · DHCP y DNS"]
    S --> H["Servidor por cable · Nginx 443"]
    C --> P["Impresora térmica local"]
```

## Navegación por cargo

```mermaid
flowchart TD
    L["S01 · Iniciar sesión"] --> R{"Cargo autorizado"}
    R --> A["Administrador · A01 Reportes"]
    A --> U["A02–A03 Configuración / Usuarios"]
    A --> E["A04–A05 Gastos"]
    A --> P["P01 Compras / Datos básicos"]
    R --> G["Gerente · G01 Inventario"]
    G --> G2["G02 Vencimientos"]
    G --> G3["G03 Entrega a Cocina"]
    G3 -->|Confirmar o volver| G
    G --> G4["G04 Baja"]
    G --> G5["G05 Carta / G06 Editar artículo"]
    G --> G7["G07 Lista diaria"]
    G7 --> P
    G --> P
    P -->|Solo Gerencia| G8["G08 Importes / G09 Desembolso"]
    G --> G10["G10 Recepción"]
    G --> G11["G11 Gastos de caja"]
    G --> G12["G12 Anulaciones"]
    G --> G13["G13 Reportes autorizados"]
    R --> C{"Caja con turno abierto"}
    C -->|No| C1["C01 Apertura"]
    C1 --> C2["C02 Cuentas por cobrar"]
    C -->|Sí| C2
    C2 --> C3["C03 Pedidos de la cuenta / Impresión"]
    C3 --> C4["C04 Medio / C05 Confirmación"]
    C3 --> C6["C06 Comprobante externo"]
    C2 --> C7["C07 Operaciones / C08 Cierre"]
    C7 --> C6
    R --> T["Atención · T01 Salón"]
    T --> T2["T02 Cuenta de mesa"]
    T --> T5["T05 Recojo / T06 Delivery"]
    T2 --> T3["T03 Borrador"]
    T5 --> T3
    T3 --> T4["T04 Enviado / Listo / Cancelado"]
    R --> K["Cocina · K01 Cola"]
    K --> K2["K02 Resolver pedido"]
```
