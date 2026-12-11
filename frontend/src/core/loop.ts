/**
 * Loop com passo fixo: a lógica/física roda sempre em `step` segundos,
 * a renderização roda a cada frame e recebe `alpha` para interpolar.
 */
export class Loop {
  private acc = 0;
  private last = 0;
  private running = false;

  constructor(
    private readonly step: number,
    private readonly update: (dt: number) => void,
    private readonly render: (alpha: number, frameDt: number) => void,
    /** Roda uma vez por frame, antes dos passos fixos (ex.: ler o input, para ele valer já neste frame). */
    private readonly beforeUpdate: (frameDt: number) => void = () => {},
  ) {}

  start(): void {
    this.running = true;
    this.last = performance.now();
    requestAnimationFrame(this.tick);
  }

  stop(): void {
    this.running = false;
  }

  private tick = (now: number): void => {
    if (!this.running) return;
    // Limita o delta para não entrar em "espiral da morte" após a aba ficar em segundo plano
    const frameDt = Math.min((now - this.last) / 1000, 0.25);
    this.last = now;
    this.acc += frameDt;
    this.beforeUpdate(frameDt);
    while (this.acc >= this.step) {
      this.update(this.step);
      this.acc -= this.step;
    }
    this.render(this.acc / this.step, frameDt);
    requestAnimationFrame(this.tick);
  };
}
