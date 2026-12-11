import { palette } from '../data/palette';
import { paintBrushStroke, paintSeal, paintWashi } from './paper';

/**
 * Tema do menu: as cores vêm da paleta oficial e as texturas (papel, pincelada, selo) são
 * pintadas aqui com ruído. Tudo vira variável CSS na raiz, e o CSS só usa as variáveis.
 */
export function applyTheme(root: HTMLElement = document.documentElement): void {
  const vars: Record<string, string> = {
    '--ink': palette.ink,
    '--paper': palette.shoji,
    '--accent': palette.accent,
    '--seal': palette.danger,
    '--wood': palette.woodDry,
    '--wood-dark': palette.woodWet,
    '--indigo': palette.nagiSuit,
    '--water': palette.waterShallow,
    '--moss': palette.moss,
    '--lantern': palette.lanternLight,
    '--paper-img': `url(${paintWashi(palette.shoji).toDataURL()})`,
    '--stroke-img': `url(${paintBrushStroke(palette.ink, 11).toDataURL()})`,
    // Pincelada clara, para ficar sobre a cena escura (abertura e tela de título)
    '--stroke-light-img': `url(${paintBrushStroke(palette.shoji, 17, 640, 44).toDataURL()})`,
    '--stroke-thin-img': `url(${paintBrushStroke(palette.ink, 23, 640, 28).toDataURL()})`,
    '--seal-mask': `url(${paintSeal().toDataURL()})`,
  };
  for (const [name, value] of Object.entries(vars)) root.style.setProperty(name, value);
}
