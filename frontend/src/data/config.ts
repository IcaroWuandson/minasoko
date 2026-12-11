/** Valores de jogo ajustáveis (o lil-gui edita estes objetos em tempo real). */
export const PHYSICS_STEP = 1 / 60;

export const playerConfig = {
  walkSpeed: 2, // andar (segurando Alt, ou pouco analógico)
  jogSpeed: 4.5, // trote: a velocidade padrão
  runSpeed: 8, // corrida (Shift)
  acceleration: 26, // m/s² ao arrancar, no chão
  deceleration: 20, // m/s² ao soltar o direcional (leve deslize)
  turnDeceleration: 55, // m/s² ao inverter a direção (freada firme)
  airControl: 0.35, // fração da aceleração no ar
  gravity: 28,
  fallGravityScale: 1.4, // a queda é mais pesada que a subida
  jumpHeight: 1.4, // altura do pulo cheio (segurando o botão)
  jumpCutScale: 0.45, // soltar o botão na subida multiplica a velocidade vertical por isto
  coyoteTime: 0.1, // pode pular um pouco depois de sair da borda
  maxFallSpeed: 40,
  landImpactMin: 13, // m/s de queda a partir do qual o pouso "pesa"
  landSlow: 0.5, // fração da velocidade horizontal mantida num pouso pesado
  landSlowTime: 0.15, // s de arranque reduzido depois de um pouso pesado
  turnTime: 0.09, // s: constante de tempo do giro (rápido no começo, assenta suave)
  maxTurnSpeed: 18, // rad/s: teto do giro
  radius: 0.35,
  height: 1.8,
  stepHeight: 0.4,
  maxSlopeDeg: 45,
  // Rolamento: sai rápido, perde velocidade no fim e passa por baixo do que só passa agachada
  rollTime: 0.6, // s
  rollSpeed: 7.5, // m/s na saída
  rollEndSpeed: 4, // m/s ao levantar
  rollSteer: 1.5, // rad/s que dá para curvar durante o rolamento
  rollCooldown: 0.25, // s até poder rolar de novo
  // Agachar
  crouchSpeed: 2.2,
  crouchHeight: 1.1,
  // Bordas: a Nagi agarra se o topo estiver entre ledgeMin e ledgeMax acima dos pés
  ledgeMin: 1.3,
  ledgeMax: 2.1,
  hangDrop: 1.7, // distância do topo da borda até os pés quando pendurada
  climbTime: 0.45,
  shimmySpeed: 1.6,
  grabCooldown: 0.35,
  // Água: até aqui a Nagi anda dentro d'água; mais fundo, volta para a margem (até saber nadar)
  wadeDepth: 1.1,
};

export const cameraConfig = {
  distance: 5,
  minDistance: 0.6,
  height: 1.5, // altura do ponto de mira acima dos pés
  fov: 60,
  sensitivity: 1,
  minPitch: -1.2,
  maxPitch: 1.1,
  collisionRadius: 0.2,
  followLerp: 18,
};
