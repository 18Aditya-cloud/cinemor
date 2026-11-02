import { MODEL_LOGOS } from '../../data/modelLogos.js';

/*
 * Who makes each model, for the model lists in Quick Create: the maker's mark (a 24x24 SVG path, from Simple Icons,
 * CC0, or LobeHub Icons, MIT: OpenAI, Black Forest Labs, Microsoft) and colour, found from the start of the model's id ("qwen/…", "openai/…"). Makers without a mark here show
 * their initials on a tile of their colour instead.
 */
const QWEN = 'M23.919 14.545 20.817 9.17l1.47-2.544a.56.56 0 0 0 0-.566l-1.633-2.83a.57.57 0 0 0-.49-.283h-6.207L12.487.402a.57.57 0 0 0-.49-.284H8.732a.56.56 0 0 0-.49.284L5.139 5.775h-2.94a.56.56 0 0 0-.49.284L.077 8.887a.56.56 0 0 0 0 .567L3.18 14.83l-1.47 2.545a.56.56 0 0 0 0 .566l1.634 2.83a.57.57 0 0 0 .49.283h6.205l1.47 2.545a.57.57 0 0 0 .49.284h3.266a.57.57 0 0 0 .49-.284l3.104-5.375h2.94a.57.57 0 0 0 .49-.283l1.634-2.828a.55.55 0 0 0-.004-.568M8.733.686l1.634 2.828-1.634 2.828H21.8L20.164 9.17H7.425L5.63 6.06Zm1.306 19.801-6.205-.002 1.634-2.83h3.265L2.201 6.344h3.267q3.182 5.517 6.367 11.032zm10.124-5.66L18.53 12l-6.532 11.315-1.634-2.83c2.129-3.673 4.25-7.351 6.373-11.028h3.592l3.102 5.374z';

const OPENAI = 'M9.205 8.658v-2.26c0-.19.072-.333.238-.428l4.543-2.616c.619-.357 1.356-.523 2.117-.523 2.854 0 4.662 2.212 4.662 4.566 0 .167 0 .357-.024.547l-4.71-2.759a.797.797 0 00-.856 0l-5.97 3.473zm10.609 8.8V12.06c0-.333-.143-.57-.429-.737l-5.97-3.473 1.95-1.118a.433.433 0 01.476 0l4.543 2.617c1.309.76 2.189 2.378 2.189 3.948 0 1.808-1.07 3.473-2.76 4.163zM7.802 12.703l-1.95-1.142c-.167-.095-.239-.238-.239-.428V5.899c0-2.545 1.95-4.472 4.591-4.472 1 0 1.927.333 2.712.928L8.23 5.067c-.285.166-.428.404-.428.737v6.898zM12 15.128l-2.795-1.57v-3.33L12 8.658l2.795 1.57v3.33L12 15.128zm1.796 7.23c-1 0-1.927-.332-2.712-.927l4.686-2.712c.285-.166.428-.404.428-.737v-6.898l1.974 1.142c.167.095.238.238.238.428v5.233c0 2.545-1.974 4.472-4.614 4.472zm-5.637-5.303l-4.544-2.617c-1.308-.761-2.188-2.378-2.188-3.948A4.482 4.482 0 014.21 6.327v5.423c0 .333.143.571.428.738l5.947 3.449-1.95 1.118a.432.432 0 01-.476 0zm-.262 3.9c-2.688 0-4.662-2.021-4.662-4.519 0-.19.024-.38.047-.57l4.686 2.71c.286.167.571.167.856 0l5.97-3.448v2.26c0 .19-.07.333-.237.428l-4.543 2.616c-.619.357-1.356.523-2.117.523zm5.899 2.83a5.947 5.947 0 005.827-4.756C22.287 18.339 24 15.84 24 13.296c0-1.665-.713-3.282-1.998-4.448.119-.5.19-.999.19-1.498 0-3.401-2.759-5.947-5.946-5.947-.642 0-1.26.095-1.88.31A5.962 5.962 0 0010.205 0a5.947 5.947 0 00-5.827 4.757C1.713 5.447 0 7.945 0 10.49c0 1.666.713 3.283 1.998 4.448-.119.5-.19 1-.19 1.499 0 3.401 2.759 5.946 5.946 5.946.642 0 1.26-.095 1.88-.309a5.96 5.96 0 004.162 1.713z';
const BFL = 'M17.113 10.248H14.56l-2.553-3.616-7.963 11.27h2.558l5.405-7.654h2.552l-5.404 7.653h2.565l5.392-7.653L24 20 19.97 20v-2.091l-2.857-4.044-2.842 4.037V20H0L12.008 3l5.105 7.249z';
const MICROSOFT = 'M11.49 2H2v9.492h9.492V2h-.002z M22 2h-9.492v9.492H22V2z M11.49 12.508H2V22h9.492v-9.492h-.002z M22 12.508h-9.492V22H22v-9.492z';

const BRANDS = {
  qwen: { name: 'Qwen · Alibaba', path: QWEN, color: '#6950EF' },
  alibaba: { name: 'Alibaba', path: MODEL_LOGOS.alibaba, color: '#FF6A00' },
  google: { name: 'Google', path: MODEL_LOGOS.gemini, color: '#8E75B2' },
  minimax: { name: 'MiniMax', path: MODEL_LOGOS.minimax, color: '#E73562' },
  kwaivgi: { name: 'Kling · Kuaishou', path: MODEL_LOGOS.kuaishou, color: '#FF4906' },
  'x-ai': { name: 'xAI', path: MODEL_LOGOS.x, color: '#111111', mono: true },
  elevenlabs: { name: 'ElevenLabs', path: MODEL_LOGOS.elevenlabs, color: '#111111', mono: true },
  bytedance: { name: 'ByteDance', path: MODEL_LOGOS.bytedance, color: '#3C8CFF' },
  openai: { name: 'OpenAI', path: OPENAI, color: '#111111', mono: true, evenodd: true },
  'black-forest-labs': { name: 'Black Forest Labs', path: BFL, color: '#111111', mono: true, evenodd: true },
  heygen: { name: 'HeyGen', initials: 'H', color: '#5B5BF7' },
  microsoft: { name: 'Microsoft', path: MICROSOFT, color: '#0078D4', evenodd: true },
  'meta-llama': { name: 'Meta', initials: 'M', color: '#0866FF' },
  deepseek: { name: 'DeepSeek', initials: 'DS', color: '#4D6BFE' },
  anthropic: { name: 'Anthropic', initials: 'A', color: '#D97757' },
  mistralai: { name: 'Mistral', initials: 'M', color: '#FA520F' },
};

/** The maker of a model id ("openai/gpt-image-…"), or null when the value is not a model id. */
export function brandOf(value) {
  const id = String(value ?? '');
  const slash = id.indexOf('/');
  if (slash < 1) return null;
  const key = id.slice(0, slash).toLowerCase();
  return BRANDS[key] || { name: key.replace(/-/g, ' '), initials: key.slice(0, 2).toUpperCase(), color: '#64748B' };
}