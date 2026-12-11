import * as THREE from 'three';
import { RAPIER, type Physics } from '../core/physics';
import type { Input } from '../core/input';
import { playerConfig as cfg } from '../data/config';

/**
 * move: chão/ar normal · roll: rolando no chão · attack: golpeando ·
 * hang: pendurada numa borda · climb: subindo a borda
 */
export type PlayerState = 'move' | 'roll' | 'attack' | 'hang' | 'climb';

const QUERY_FLAGS = RAPIER.QueryFilterFlags.EXCLUDE_SENSORS | RAPIER.QueryFilterFlags.EXCLUDE_DYNAMIC;
const IDENTITY = { x: 0, y: 0, z: 0, w: 1 };
const UP = new THREE.Vector3(0, 1, 0);

/**
 * Controlador de personagem cinemático (Rapier KinematicCharacterController):
 * subida de degraus, aderência ao chão, limite de rampa, pulo com coyote time,
 * agachar e pendurar/subir em bordas.
 */
export class PlayerController {
  readonly body: RAPIER.RigidBody;
  readonly collider: RAPIER.Collider;
  readonly object = new THREE.Group(); // visual (interpolado)
  readonly velocity = new THREE.Vector3();
  state: PlayerState = 'move';
  grounded = false;
  crouching = false;
  /** 0 = em pé, 1 = agachada (suavizado; para visual e câmera). */
  crouchBlend = 0;
  /** Para onde o personagem está virado (yaw, radianos). */
  facing = 0;
  /** Velocidade lateral ao andar pendurada (m/s, com sinal). */
  shimmyVelocity = 0;
  /** Velocidade de queda (m/s, positiva) no último toque no chão. */
  landImpact = 0;
  /** Conta os pulos dados: o animador usa para tocar o impulso uma vez por pulo. */
  jumpCount = 0;
  /** Yaw do visual já interpolado (o que está na tela neste frame). */
  visualFacing = 0;
  /** Qual golpe do combo está em curso (0, 1 ou 2). */
  attackIndex = 0;
  /** Quantas coisas os golpes já acertaram (para efeitos e testes). */
  attackHits = 0;

  private readonly cc: RAPIER.KinematicCharacterController;
  private readonly prevPos = new THREE.Vector3();
  private readonly currPos = new THREE.Vector3();
  private prevFacing = 0;
  private airTime = 0;
  /** Subindo de um pulo com o botão ainda segurado (soltar corta a subida). */
  private jumpRising = false;
  private landSlowTimer = 0;
  private rollT = 0;
  private airJumpsLeft = cfg.airJumps;
  /** Progresso do mortal (0 a 1); -1 = não está dando mortal. */
  private flipT = -1;
  private attackT = 0;
  private attackQueued = false;
  private attackHitDone = false;
  private readonly hitShape = new RAPIER.Ball(cfg.attackRadius);
  private rollCooldown = 0;
  private readonly rollDir = new THREE.Vector3();
  private grabCooldown = 0;
  private readonly standHalf = cfg.height / 2 - cfg.radius;
  private readonly crouchHalf = cfg.crouchHeight / 2 - cfg.radius;
  private halfHeight = this.standHalf;
  private readonly wish = new THREE.Vector3();

  // Borda atual
  private readonly ledgePoint = new THREE.Vector3(); // ponto na quina (topo da parede)
  private readonly ledgeNormal = new THREE.Vector3(); // normal horizontal da parede (aponta para fora)
  private readonly climbFrom = new THREE.Vector3();
  private readonly climbTo = new THREE.Vector3();
  private climbT = 0;

  constructor(
    private readonly physics: Physics,
    spawn: THREE.Vector3,
    visual: THREE.Object3D = makePlaceholderMesh(),
  ) {
    const world = physics.world;
    this.body = world.createRigidBody(
      RAPIER.RigidBodyDesc.kinematicPositionBased().setTranslation(
        spawn.x,
        spawn.y + this.standHalf + cfg.radius,
        spawn.z,
      ),
    );
    this.collider = world.createCollider(RAPIER.ColliderDesc.capsule(this.standHalf, cfg.radius), this.body);

    this.cc = world.createCharacterController(0.02);
    this.cc.setUp({ x: 0, y: 1, z: 0 });
    this.cc.enableAutostep(cfg.stepHeight, 0.2, true);
    this.cc.enableSnapToGround(0.3);
    this.cc.setMaxSlopeClimbAngle(THREE.MathUtils.degToRad(cfg.maxSlopeDeg));
    this.cc.setMinSlopeSlideAngle(THREE.MathUtils.degToRad(cfg.maxSlopeDeg + 5));
    this.cc.setApplyImpulsesToDynamicBodies(true);
    this.cc.setCharacterMass(70);

    this.object.add(visual);
    this.readFeet(this.currPos);
    this.prevPos.copy(this.currPos);
  }

  /** Tempo no ar (s); 0 no chão. */
  get airborneTime(): number {
    return this.airTime;
  }

  /** Progresso do rolamento (0 a 1). */
  get rollProgress(): number {
    return this.state === 'roll' ? this.rollT : 0;
  }

  /** Progresso do golpe atual (0 a 1). */
  get attackProgress(): number {
    return this.state === 'attack' ? this.attackT : 0;
  }

  /** Progresso do mortal no ar (0 a 1); 0 quando não está dando mortal. */
  get flipProgress(): number {
    return Math.max(0, this.flipT);
  }

  /** Progresso da subida da borda (0 a 1). */
  get climbProgress(): number {
    return this.state === 'climb' ? this.climbT : 0;
  }

  /** Passo fixo. `cameraYaw` define o que é "frente" para o input. */
  fixedUpdate(dt: number, input: Input, cameraYaw: number): void {
    // Direção desejada relativa à câmera
    const sin = Math.sin(cameraYaw);
    const cos = Math.cos(cameraYaw);
    // frente da câmera = (-sin, 0, -cos); direita = (cos, 0, -sin)
    this.wish.set(
      input.move.x * cos - input.move.y * sin,
      0,
      -input.move.x * sin - input.move.y * cos,
    );
    if (this.wish.lengthSq() > 1) this.wish.normalize();
    this.prevFacing = this.facing;
    this.shimmyVelocity = 0;
    this.grabCooldown = Math.max(0, this.grabCooldown - dt);
    this.rollCooldown = Math.max(0, this.rollCooldown - dt);

    if (this.state === 'roll') this.updateRoll(dt);
    else if (this.state === 'attack') this.updateAttack(dt, input);
    else if (this.state === 'hang') this.updateHang(dt, input);
    else if (this.state === 'climb') this.updateClimb(dt);
    else this.updateMove(dt, input);

    const target = this.crouching ? 1 : 0;
    this.crouchBlend += (target - this.crouchBlend) * Math.min(1, dt * 14);
  }

  // ---------- estado: mover ----------

  private updateMove(dt: number, input: Input): void {
    // Rolar (só no chão; apertado no ar, fica guardado e sai ao pousar)
    if (this.grounded && this.rollCooldown <= 0 && input.consume('roll')) {
      this.startRoll();
      this.updateRoll(dt);
      return;
    }

    // Atacar (só no chão; agachada, levanta para golpear se houver espaço)
    if (this.grounded && input.consume('attack') && this.setCrouch(false)) {
      this.startAttack(0);
      this.updateAttack(dt, input);
      return;
    }

    // Agachar (só no chão); correr ou pular levanta, se houver espaço
    if (input.consume('crouch') && this.grounded) this.setCrouch(!this.crouching);
    if (this.crouching && input.sprint) this.setCrouch(false);

    const speed = this.crouching
      ? cfg.crouchSpeed
      : input.sprint
        ? cfg.runSpeed
        : input.walk
          ? cfg.walkSpeed
          : cfg.jogSpeed;

    // Velocidade horizontal: vai até o alvo como vetor (a diagonal não acelera mais que a reta).
    // Arrancar, soltar e inverter têm taxas diferentes: é daí que vem a sensação de peso.
    const hasInput = this.wish.lengthSq() > 1e-4;
    const against = this.velocity.x * this.wish.x + this.velocity.z * this.wish.z < 0;
    let rate = !hasInput ? cfg.deceleration : against ? cfg.turnDeceleration : cfg.acceleration;
    if (!this.grounded) rate *= cfg.airControl;
    this.landSlowTimer = Math.max(0, this.landSlowTimer - dt);
    if (this.landSlowTimer > 0 && hasInput) rate *= 0.4; // recuperando de um pouso pesado
    const dx = this.wish.x * speed - this.velocity.x;
    const dz = this.wish.z * speed - this.velocity.z;
    const dist = Math.hypot(dx, dz);
    const maxDelta = rate * dt;
    if (dist <= maxDelta) {
      this.velocity.x += dx;
      this.velocity.z += dz;
    } else {
      this.velocity.x += (dx / dist) * maxDelta;
      this.velocity.z += (dz / dist) * maxDelta;
    }

    // Gravidade e pulo
    const wasGrounded = this.grounded;
    this.airTime = this.grounded ? 0 : this.airTime + dt;
    const canJump = this.grounded || this.airTime < cfg.coyoteTime;
    if (canJump && input.consume('jump') && (!this.crouching || this.setCrouch(false))) {
      this.velocity.y = Math.sqrt(2 * cfg.gravity * cfg.jumpHeight);
      this.airTime = cfg.coyoteTime; // impede pulo duplo via coyote
      this.jumpRising = true;
      this.jumpCount++;
    } else if (!canJump && this.airJumpsLeft > 0 && !this.groundIsClose() && input.consume('jump')) {
      // Segundo pulo, no ar, com mortal
      this.velocity.y = Math.sqrt(2 * cfg.gravity * cfg.airJumpHeight);
      this.airJumpsLeft--;
      this.jumpRising = true;
      this.flipT = 0;
    }
    if (this.flipT >= 0) {
      this.flipT += dt / cfg.flipTime;
      if (this.flipT >= 1) this.flipT = -1;
    }
    // Altura variável: soltar o botão durante a subida corta o pulo
    if (this.jumpRising) {
      if (this.velocity.y <= 0) this.jumpRising = false;
      else if (!input.jumpHeld) {
        this.velocity.y *= cfg.jumpCutScale;
        this.jumpRising = false;
      }
    }
    const fallSpeed = this.applyGravity(dt);
    const next = this.moveWithCollision(dt, wasGrounded);

    // Pouso: guarda o impacto; se for pesado, perde parte da velocidade e demora a rearrancar
    if (this.grounded) {
      this.airJumpsLeft = cfg.airJumps;
      this.flipT = -1;
    }
    if (this.grounded && !wasGrounded) {
      this.jumpRising = false;
      this.landImpact = Math.max(0, fallSpeed);
      const heavy = THREE.MathUtils.clamp((this.landImpact - cfg.landImpactMin) / 6, 0, 1);
      if (heavy > 0) {
        const keep = THREE.MathUtils.lerp(1, cfg.landSlow, heavy);
        this.velocity.x *= keep;
        this.velocity.z *= keep;
        this.landSlowTimer = cfg.landSlowTime;
      }
    }

    // Giro amortecido para a direção do input: rápido no começo, assenta suave.
    // Correndo, o giro é um pouco mais largo.
    if (this.wish.lengthSq() > 0.01) {
      const speedT = Math.min(1, Math.hypot(this.velocity.x, this.velocity.z) / cfg.runSpeed);
      const turnTime = cfg.turnTime * (1 + 0.6 * speedT);
      const diff = angleDiff(this.facing, Math.atan2(this.wish.x, this.wish.z));
      const maxStep = cfg.maxTurnSpeed * dt;
      this.facing += THREE.MathUtils.clamp(diff * (1 - Math.exp(-dt / turnTime)), -maxStep, maxStep);
    }

    // Tentar agarrar uma borda: no ar, sem subir rápido, empurrando contra a parede
    // (airTime evita agarrar num quadro isolado "no ar" enquanto anda no chão)
    if (!this.grounded && this.airTime > 0.08 && this.grabCooldown <= 0 && this.velocity.y < 3 && this.wish.lengthSq() > 0.1) {
      this.tryGrab(next, this.wish.clone().normalize());
    }
  }

  /** Aplica a gravidade (mais pesada na queda) e devolve a velocidade de queda resultante. */
  private applyGravity(dt: number): number {
    const gravity = cfg.gravity * (this.velocity.y < 0 ? cfg.fallGravityScale : 1);
    this.velocity.y = Math.max(this.velocity.y - gravity * dt, -cfg.maxFallSpeed);
    return -this.velocity.y;
  }

  /** Move a cápsula pela velocidade atual, com colisão; atualiza `grounded` e devolve a nova posição. */
  private moveWithCollision(dt: number, wasGrounded: boolean): THREE.Vector3 {
    // No chão não se empurra para baixo: a aderência (snap) já mantém os pés no piso. Empurrar
    // contra o chão fazia o Rapier devolver movimento zero em alguns passos (trancos no plano,
    // travar em escadas e rampas).
    const desiredY = wasGrounded && this.velocity.y < 0 ? 0 : this.velocity.y * dt;
    const desired = { x: this.velocity.x * dt, y: desiredY, z: this.velocity.z * dt };
    this.cc.computeColliderMovement(this.collider, desired, QUERY_FLAGS);
    const moved = this.cc.computedMovement();
    const t = this.body.translation();
    const next = new THREE.Vector3(t.x + moved.x, t.y + moved.y, t.z + moved.z);
    this.body.setNextKinematicTranslation(next);

    this.grounded = this.cc.computedGrounded();
    if (this.grounded && this.velocity.y < 0) this.velocity.y = 0;
    if (this.velocity.y > 0 && moved.y < desired.y * 0.5) this.velocity.y = 0; // bateu a cabeça
    if (dt > 0) {
      this.velocity.x = moved.x / dt;
      this.velocity.z = moved.z / dt;
    }
    return next;
  }

  /** Caindo e já quase no chão? Aí o aperto de pulo fica guardado para o pulo normal ao pousar. */
  private groundIsClose(): boolean {
    if (this.velocity.y >= 0) return false;
    const t = this.body.translation();
    const feetY = t.y - this.halfHeight - cfg.radius;
    const hit = this.physics.world.castRay(
      new RAPIER.Ray({ x: t.x, y: feetY + 0.05, z: t.z }, { x: 0, y: -1, z: 0 }),
      0.45,
      true,
      QUERY_FLAGS,
      undefined,
      this.collider,
    );
    return hit !== null;
  }

  // ---------- estado: atacando ----------

  private startAttack(index: number): void {
    this.state = 'attack';
    this.attackIndex = index;
    this.attackT = 0;
    this.attackQueued = false;
    this.attackHitDone = false;
  }

  private updateAttack(dt: number, input: Input): void {
    // Rolar cancela o golpe a qualquer momento: a esquiva tem que responder
    if (this.rollCooldown <= 0 && input.consume('roll')) {
      this.startRoll();
      this.updateRoll(dt);
      return;
    }
    if (this.attackIndex < cfg.attackTimes.length - 1 && input.consume('attack')) this.attackQueued = true;
    this.attackT = Math.min(1, this.attackT + dt / cfg.attackTimes[this.attackIndex]);
    const t = this.attackT;

    // No começo do golpe ainda dá para mirar com o direcional
    if (t < 0.3 && this.wish.lengthSq() > 0.01) {
      const diff = angleDiff(this.facing, Math.atan2(this.wish.x, this.wish.z));
      const maxStep = cfg.maxTurnSpeed * dt;
      this.facing += THREE.MathUtils.clamp(diff, -maxStep, maxStep);
    }

    // Passo à frente junto com o golpe: sobe e desce como um arco
    const lunge = cfg.attackLunge[this.attackIndex] * Math.sin(Math.PI * THREE.MathUtils.clamp((t - 0.1) / 0.5, 0, 1));
    const fx = Math.sin(this.facing);
    const fz = Math.cos(this.facing);
    this.velocity.x = fx * lunge;
    this.velocity.z = fz * lunge;

    const wasGrounded = this.grounded;
    this.airTime = this.grounded ? 0 : this.airTime + dt;
    this.applyGravity(dt);
    this.moveWithCollision(dt, wasGrounded);

    if (!this.attackHitDone && t >= cfg.attackHitAt) {
      this.attackHitDone = true;
      this.strike(fx, fz);
    }

    if (this.attackQueued && t >= cfg.attackChainAt) this.startAttack(this.attackIndex + 1);
    else if (t >= 1 || this.airTime > 0.15) this.state = 'move'; // acabou, ou o chão sumiu
  }

  /** O golpe acerta: empurra o que for empurrável dentro do alcance, à frente. */
  private strike(fx: number, fz: number): void {
    const t = this.body.translation();
    const center = { x: t.x + fx * cfg.attackReach, y: t.y + 0.1, z: t.z + fz * cfg.attackReach };
    // Primeiro junta os corpos, depois empurra: o Rapier não deixa mexer num corpo no meio da consulta
    const struck = new Map<number, RAPIER.RigidBody>();
    this.physics.world.intersectionsWithShape(
      center,
      IDENTITY,
      this.hitShape,
      (collider) => {
        const body = collider.parent();
        if (body && body.isDynamic()) struck.set(body.handle, body);
        return true;
      },
      RAPIER.QueryFilterFlags.EXCLUDE_SENSORS,
    );
    for (const body of struck.values()) {
      const push = body.mass() * cfg.attackKnockback;
      body.applyImpulse({ x: fx * push, y: push * 0.35, z: fz * push }, true);
      this.attackHits++;
    }
  }

  // ---------- estado: rolando ----------

  /** Começa a rolar para onde o direcional aponta (ou para a frente, sem direcional). */
  private startRoll(): void {
    if (this.wish.lengthSq() > 0.01) this.rollDir.copy(this.wish).normalize();
    else this.rollDir.set(Math.sin(this.facing), 0, Math.cos(this.facing));
    this.state = 'roll';
    this.rollT = 0;
    this.jumpRising = false;
    this.landSlowTimer = 0;
    this.setCrouch(true); // cápsula baixa: rola por baixo do que só passa agachada
  }

  private updateRoll(dt: number): void {
    this.rollT = Math.min(1, this.rollT + dt / cfg.rollTime);

    // Dá para curvar um pouco, não para mudar de ideia
    if (this.wish.lengthSq() > 0.01) {
      const diff = angleDiff(Math.atan2(this.rollDir.x, this.rollDir.z), Math.atan2(this.wish.x, this.wish.z));
      const maxStep = cfg.rollSteer * dt;
      this.rollDir.applyAxisAngle(UP, THREE.MathUtils.clamp(diff, -maxStep, maxStep));
    }
    const heading = Math.atan2(this.rollDir.x, this.rollDir.z);
    const turn = angleDiff(this.facing, heading);
    this.facing += THREE.MathUtils.clamp(turn, -cfg.maxTurnSpeed * dt, cfg.maxTurnSpeed * dt);

    // Sai rápido e perde velocidade na segunda metade, até a de levantar
    const speed = THREE.MathUtils.lerp(cfg.rollSpeed, cfg.rollEndSpeed, smoothstep(0.45, 1, this.rollT));
    this.velocity.x = this.rollDir.x * speed;
    this.velocity.z = this.rollDir.z * speed;

    const wasGrounded = this.grounded;
    this.airTime = this.grounded ? 0 : this.airTime + dt;
    this.applyGravity(dt);
    this.moveWithCollision(dt, wasGrounded);

    // Acabou: volta ao movimento normal. Sem espaço para levantar (rolou para baixo de algo),
    // fica agachada. Se rolar para fora de uma beirada, termina a cambalhota no ar.
    if (this.rollT >= 1) {
      this.state = 'move';
      this.rollCooldown = cfg.rollCooldown;
      this.setCrouch(false);
    }
  }

  /** Muda a altura da cápsula mantendo os pés no lugar. Retorna false se não há espaço para levantar. */
  private setCrouch(crouch: boolean): boolean {
    if (crouch === this.crouching) return true;
    const t = this.body.translation();
    const feetY = t.y - this.halfHeight - cfg.radius;
    const newHalf = crouch ? this.crouchHalf : this.standHalf;
    const center = { x: t.x, y: feetY + cfg.radius + newHalf, z: t.z };
    if (!crouch && !this.isFree(center, newHalf)) return false;
    this.collider.setHalfHeight(newHalf);
    this.halfHeight = newHalf;
    this.body.setTranslation(center, true);
    this.body.setNextKinematicTranslation(center);
    // O colisor só acompanha o corpo no próximo passo; sincroniza já para o cálculo deste quadro
    this.physics.world.propagateModifiedBodyPositionsToColliders();
    this.crouching = crouch;
    return true;
  }

  /** Verifica se uma cápsula (raio um pouco menor, para não tocar o chão) cabe ali. */
  private isFree(center: { x: number; y: number; z: number }, half: number): boolean {
    const probe = new RAPIER.Capsule(half, cfg.radius * 0.9);
    const lifted = { x: center.x, y: center.y + 0.05, z: center.z };
    return (
      this.physics.world.intersectionWithShape(lifted, IDENTITY, probe, QUERY_FLAGS, undefined, this.collider) === null
    );
  }

  // ---------- bordas ----------

  /**
   * Procura uma borda à frente: raio horizontal acha a parede, raio de cima para baixo acha o topo.
   * Se o topo estiver na altura das mãos e houver espaço em cima, a Nagi se pendura.
   */
  private tryGrab(center: THREE.Vector3, dir: THREE.Vector3): void {
    const feetY = center.y - this.halfHeight - cfg.radius;
    const ledge = this.findLedge(center.x, center.z, feetY, dir);
    if (!ledge) return;

    if (this.crouching) this.setCrouch(false);
    this.state = 'hang';
    this.grounded = false;
    this.velocity.set(0, 0, 0);
    this.ledgePoint.copy(ledge.point);
    this.ledgeNormal.copy(ledge.normal);
    this.facing = Math.atan2(-ledge.normal.x, -ledge.normal.z);
    this.body.setNextKinematicTranslation(this.hangCenter());
  }

  private findLedge(
    x: number,
    z: number,
    feetY: number,
    dir: THREE.Vector3,
  ): { point: THREE.Vector3; normal: THREE.Vector3 } | null {
    const world = this.physics.world;
    const chestY = feetY + cfg.ledgeMin + 0.05;
    const reach = cfg.radius + 0.45;
    const wallHit = world.castRayAndGetNormal(
      new RAPIER.Ray({ x, y: chestY, z }, { x: dir.x, y: 0, z: dir.z }),
      reach,
      true,
      QUERY_FLAGS,
      undefined,
      this.collider,
    );
    if (!wallHit || Math.abs(wallHit.normal.y) > 0.3) return null;
    const normal = new THREE.Vector3(wallHit.normal.x, 0, wallHit.normal.z).normalize();
    // Só agarra se estiver empurrando contra a parede
    if (dir.dot(normal) > -0.5) return null;

    const wall = new THREE.Vector3(x + dir.x * wallHit.timeOfImpact, 0, z + dir.z * wallHit.timeOfImpact);
    // Raio de cima para baixo, um pouco para dentro do topo
    const topY = feetY + cfg.ledgeMax + 0.3;
    const inX = wall.x - normal.x * 0.25;
    const inZ = wall.z - normal.z * 0.25;
    const range = cfg.ledgeMax - cfg.ledgeMin + 0.3;
    const topHit = world.castRayAndGetNormal(
      new RAPIER.Ray({ x: inX, y: topY, z: inZ }, { x: 0, y: -1, z: 0 }),
      range,
      true,
      QUERY_FLAGS,
      undefined,
      this.collider,
    );
    if (!topHit || topHit.normal.y < 0.8 || topHit.timeOfImpact <= 0.001) return null;
    const ledgeY = topY - topHit.timeOfImpact;
    const rel = ledgeY - feetY;
    if (rel < cfg.ledgeMin || rel > cfg.ledgeMax) return null;

    // Precisa haver espaço para ficar em pé em cima
    const standX = wall.x - normal.x * (cfg.radius + 0.15);
    const standZ = wall.z - normal.z * (cfg.radius + 0.15);
    if (!this.isFree({ x: standX, y: ledgeY + cfg.radius + this.standHalf + 0.02, z: standZ }, this.standHalf)) {
      return null;
    }
    return { point: new THREE.Vector3(wall.x, ledgeY, wall.z), normal };
  }

  private hangCenter(point = this.ledgePoint): THREE.Vector3 {
    return new THREE.Vector3(
      point.x + this.ledgeNormal.x * (cfg.radius + 0.02),
      point.y - cfg.hangDrop + cfg.radius + this.halfHeight,
      point.z + this.ledgeNormal.z * (cfg.radius + 0.02),
    );
  }

  // ---------- estado: pendurada ----------

  private updateHang(dt: number, input: Input): void {
    this.grounded = false;
    this.airTime = 0;
    this.airJumpsLeft = cfg.airJumps;
    this.flipT = -1;
    this.velocity.set(0, 0, 0);
    const n = this.ledgeNormal;

    // Soltar: C, ou empurrar para longe da parede
    if (input.consume('crouch') || this.wish.dot(n) > 0.7) {
      this.state = 'move';
      this.grabCooldown = cfg.grabCooldown;
      return;
    }

    // Subir
    if (input.consume('jump')) {
      this.state = 'climb';
      this.climbT = 0;
      const t = this.body.translation();
      this.climbFrom.set(t.x, t.y, t.z);
      this.climbTo.set(
        this.ledgePoint.x - n.x * (cfg.radius + 0.15),
        this.ledgePoint.y + cfg.radius + this.halfHeight + 0.02,
        this.ledgePoint.z - n.z * (cfg.radius + 0.15),
      );
      return;
    }

    // Andar de lado ao longo da borda (shimmy)
    const tangent = new THREE.Vector3(-n.z, 0, n.x);
    const lateral = this.wish.dot(tangent);
    if (Math.abs(lateral) > 0.2) {
      const step = tangent.multiplyScalar(lateral * cfg.shimmySpeed * dt);
      this.cc.computeColliderMovement(this.collider, { x: step.x, y: 0, z: step.z }, QUERY_FLAGS);
      const moved = this.cc.computedMovement();
      const t = this.body.translation();
      const cx = t.x + moved.x;
      const cz = t.z + moved.z;
      const feetY = this.ledgePoint.y - cfg.hangDrop;
      const ledge = this.findLedge(cx, cz, feetY, n.clone().negate());
      if (ledge && Math.abs(ledge.point.y - this.ledgePoint.y) < 0.2) {
        this.shimmyVelocity = (Math.hypot(moved.x, moved.z) / dt) * Math.sign(lateral);
        this.ledgePoint.copy(ledge.point);
        this.ledgeNormal.copy(ledge.normal);
        this.facing = Math.atan2(-ledge.normal.x, -ledge.normal.z);
        this.body.setNextKinematicTranslation(this.hangCenter());
      }
    }
  }

  // ---------- estado: subindo ----------

  private updateClimb(dt: number): void {
    this.climbT = Math.min(1, this.climbT + dt / cfg.climbTime);
    const t = this.climbT;
    const up = smoothstep(0, 0.6, t); // primeiro sobe…
    const fwd = smoothstep(0.45, 1, t); // …depois vai para cima do topo
    const p = new THREE.Vector3(
      THREE.MathUtils.lerp(this.climbFrom.x, this.climbTo.x, fwd),
      THREE.MathUtils.lerp(this.climbFrom.y, this.climbTo.y, up),
      THREE.MathUtils.lerp(this.climbFrom.z, this.climbTo.z, fwd),
    );
    this.body.setNextKinematicTranslation(p);
    if (t >= 1) {
      this.state = 'move';
      this.grounded = true;
      // Já empurrando para a frente? Sai andando em vez de parar em cima da borda.
      const forward = -(this.wish.x * this.ledgeNormal.x + this.wish.z * this.ledgeNormal.z);
      if (forward > 0.3) this.velocity.set(this.wish.x * cfg.walkSpeed, 0, this.wish.z * cfg.walkSpeed);
      else this.velocity.set(0, 0, 0);
      this.grabCooldown = cfg.grabCooldown;
    }
  }

  // ---------- render ----------

  /** Depois do physics.step(): guarda a posição para interpolar. */
  postPhysics(): void {
    this.prevPos.copy(this.currPos);
    this.readFeet(this.currPos);
  }

  /** Atualiza o visual interpolando entre os dois últimos passos de física. */
  render(alpha: number): void {
    this.object.position.lerpVectors(this.prevPos, this.currPos, alpha);
    this.visualFacing = this.prevFacing + angleDiff(this.prevFacing, this.facing) * alpha;
    this.object.rotation.y = this.visualFacing;
  }

  /** Posição dos pés no último passo de física. */
  get feet(): THREE.Vector3 {
    return this.currPos;
  }

  /** Vira a Nagi de uma vez para `yaw` (rad), sem girar até lá. */
  face(yaw: number): void {
    this.facing = yaw;
    this.prevFacing = yaw;
    this.visualFacing = yaw;
    this.object.rotation.y = yaw;
  }

  teleport(p: THREE.Vector3): void {
    if (this.crouching) this.setCrouch(false);
    this.state = 'move';
    this.body.setTranslation({ x: p.x, y: p.y + this.halfHeight + cfg.radius, z: p.z }, true);
    this.velocity.set(0, 0, 0);
    this.jumpRising = false;
    this.landSlowTimer = 0;
    this.rollCooldown = 0;
    this.airJumpsLeft = cfg.airJumps;
    this.flipT = -1;
    this.readFeet(this.currPos);
    this.prevPos.copy(this.currPos);
  }

  private readFeet(out: THREE.Vector3): void {
    const t = this.body.translation();
    out.set(t.x, t.y - this.halfHeight - cfg.radius, t.z);
  }

  dispose(): void {
    this.physics.world.removeCharacterController(this.cc);
  }
}

function angleDiff(a: number, b: number): number {
  return Math.atan2(Math.sin(b - a), Math.cos(b - a));
}

function smoothstep(e0: number, e1: number, x: number): number {
  const t = THREE.MathUtils.clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
}

/** Cápsula provisória com um "nariz" para ver a direção (fase 2 troca por modelo animado). */
function makePlaceholderMesh(): THREE.Object3D {
  const g = new THREE.Group();
  const body = new THREE.Mesh(
    new THREE.CapsuleGeometry(cfg.radius, cfg.height - cfg.radius * 2, 6, 16),
    new THREE.MeshStandardMaterial({ color: 0x3fa34d, roughness: 0.6 }),
  );
  body.position.y = cfg.height / 2;
  body.castShadow = true;
  const nose = new THREE.Mesh(
    new THREE.BoxGeometry(0.15, 0.15, 0.3),
    new THREE.MeshStandardMaterial({ color: 0xf2d16b }),
  );
  nose.position.set(0, cfg.height * 0.78, cfg.radius);
  nose.castShadow = true;
  g.add(body, nose);
  return g;
}
