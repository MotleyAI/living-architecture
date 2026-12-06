// la's stealth config: the stealth file loaded through trmv's resolver, its refusals, and the private store's id and path.
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, realpathSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ConfigError } from '../../trmv/src/config/index.js';
import { loadConfig, openspecStoreId, openspecStorePath } from '../src/config/index.js';
import { run } from './cli-run.js';

function write(path: string, text: string): string {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, text);
  return path;
}

function repo(): string {
  const root = realpathSync(mkdtempSync(join(tmpdir(), 'la-stealth-')));
  execFileSync('git', ['init', '-q', '-b', 'main'], { cwd: root, stdio: 'pipe' });
  return root;
}

function stealth(root: string, text: string): string {
  return write(join(root, '.git', 'living-architecture', 'living-architecture.yaml'), `format: 0.14.0\n${text}`);
}

function configError(root: string): string {
  try {
    loadConfig(root);
  } catch (error) {
    expect(error).toBeInstanceOf(ConfigError);
    return (error as Error).message;
  }
  throw new Error('no ConfigError');
}

describe('openspecStoreId', () => {
  it('is la- and twelve hex digits of the path digest', () => {
    expect(openspecStoreId('/x/.git/living-architecture')).toBe('la-e9f5a185b6df');
  });

  it('follows the stealth dir', () => {
    const dir = join(repo(), '.git', 'living-architecture');
    expect(openspecStoreId(dir)).toBe(`la-${createHash('sha256').update(dir).digest('hex').slice(0, 12)}`);
  });
});

describe('openspecStorePath', () => {
  const id = 'la-0123456789ab';
  const homeStore = `/h/.local/share/living-architecture/openspec/${id}`;
  const windowsHomeStore = `C:\\Users\\u\\AppData\\Local\\living-architecture\\openspec\\${id}`;

  afterEach(() => vi.unstubAllEnvs());

  it.each([
    ['absolute', { XDG_DATA_HOME: '/d' }, `/d/living-architecture/openspec/${id}`],
    ['unset', {}, homeStore],
    ['empty', { XDG_DATA_HOME: '' }, homeStore],
    ['relative', { XDG_DATA_HOME: 'data' }, homeStore],
    ['unnormalized', { XDG_DATA_HOME: '//d/./x/../data' }, `/d/data/living-architecture/openspec/${id}`],
  ])('follows an XDG_DATA_HOME that is %s', (_name, env, expected) => {
    expect(openspecStorePath(id, env, '/h', false)).toBe(expected);
  });

  it.each([
    ['absolute', { LOCALAPPDATA: 'D:\\data' }, `D:\\data\\living-architecture\\openspec\\${id}`],
    ['unset', {}, windowsHomeStore],
    ['empty', { LOCALAPPDATA: '' }, windowsHomeStore],
    ['relative', { LOCALAPPDATA: 'data' }, windowsHomeStore],
    ['drive-relative', { LOCALAPPDATA: '\\data' }, windowsHomeStore],
    ['non-letter-drive', { LOCALAPPDATA: '1:\\data' }, windowsHomeStore],
    ['incomplete-unc', { LOCALAPPDATA: '\\\\srv' }, windowsHomeStore],
    ['unnormalized', { LOCALAPPDATA: 'D:/x/../data' }, `D:\\data\\living-architecture\\openspec\\${id}`],
    ['unc', { LOCALAPPDATA: '\\\\srv\\share' }, `\\\\srv\\share\\living-architecture\\openspec\\${id}`],
  ])('follows a LOCALAPPDATA that is %s on Windows', (_name, env, expected) => {
    expect(openspecStorePath(id, env, 'C:\\Users\\u', true)).toBe(expected);
  });

  it('is shared by a linked worktree', () => {
    const root = repo();
    stealth(root, 'openspec: true\n');
    const linked = join(realpathSync(mkdtempSync(join(tmpdir(), 'la-stealth-wt-'))), 'wt');
    const git = (...argv: string[]): void => {
      execFileSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@example.invalid', ...argv], { cwd: root, stdio: 'pipe' });
    };
    git('commit', '-q', '--allow-empty', '-m', 'init');
    git('worktree', 'add', '-q', '-b', 'feat', linked);
    vi.stubEnv('XDG_DATA_HOME', '/d');
    const expected = `/d/living-architecture/openspec/${openspecStoreId(join(root, '.git', 'living-architecture'))}\n`;
    const printed = [root, linked].map((cwd) => run(cwd, 'la-config', ['get', 'openspec_store_path']).out);
    expect(printed).toEqual([expected, expected]);
  });
});

describe('loadConfig in stealth', () => {
  it('loads the stealth file', () => {
    const root = repo();
    stealth(root, 'tracker: none\n');
    expect(loadConfig(root).tracker).toBe('none');
  });

  it('refuses the local file', () => {
    const root = repo();
    stealth(root, 'tracker: none\n');
    write(join(root, 'living-architecture.local.yaml'), 'tracker: github\n');
    expect(configError(root)).toContain('living-architecture.local.yaml');
  });

  it('refuses architecture: true, naming the file', () => {
    const root = repo();
    const path = stealth(root, 'architecture: true\n');
    const message = configError(root);
    expect(message).toContain('architecture');
    expect(message).toContain(path);
  });

  it('refuses a core leak token', () => {
    const root = repo();
    stealth(root, 'leaks: {allow: [trmv]}\n');
    expect(configError(root)).toContain('trmv');
  });

  it('allows waivable leak tokens', () => {
    const root = repo();
    stealth(root, 'leaks: {allow: [arc42, pr-plan]}\n');
    expect(loadConfig(root).leaks.allow).toEqual(['arc42', 'pr-plan']);
  });

  it('refuses leaks in a root file', () => {
    const root = repo();
    write(join(root, 'living-architecture.yaml'), 'format: 0.14.0\nleaks: {allow: [arc42]}\n');
    expect(configError(root)).toContain('leaks');
  });
});
