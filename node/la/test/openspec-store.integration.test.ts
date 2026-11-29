// The stealth private OpenSpec store against the real OpenSpec CLI (`openspec` on PATH), through the built bins
// (run `npm run build` first).
import { spawnSync, type SpawnSyncReturns } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, statSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { currentFormat } from '../../trmv/src/config/index.js';
import { NODE_ROOT } from '../../trmv/test/helpers.js';

let root: string;
let repo: string;
let env: Record<string, string>;

function run(command: string, ...argv: string[]): SpawnSyncReturns<string> {
  return spawnSync(command, argv, { cwd: repo, env, encoding: 'utf8' });
}

function value(key: string): string {
  const proc = run('la-config', 'get', key);
  expect(proc.status, proc.stderr).toBe(0);
  return proc.stdout.trim();
}

/** Run the store setup of `/la:openspec-init`; the store's id and path. */
function setUpStore(): [string, string] {
  const [id, path] = [value('openspec_store'), value('openspec_store_path')];
  expect(path).not.toBe('');
  const proc = run('openspec', 'store', 'setup', id, '--path', path, '--init-git');
  expect(proc.status, proc.stdout + proc.stderr).toBe(0);
  return [id, path];
}

/** The working tree and la's stealth directory: a file's text, null for a directory. */
function listing(): Record<string, string | null> {
  const kept = (rel: string): boolean => rel.split(/[\\/]/)[0] !== '.git' || /^\.git[\\/]living-architecture([\\/]|$)/.test(rel);
  const paths = (readdirSync(repo, { recursive: true }) as string[]).filter(kept);
  return Object.fromEntries(
    paths.sort().map((rel) => [rel, statSync(join(repo, rel)).isFile() ? readFileSync(join(repo, rel), 'latin1') : null]),
  );
}

beforeEach(() => {
  expect(spawnSync('openspec', ['--version']).status, 'the OpenSpec CLI is not on PATH').toBe(0);
  root = realpathSync(mkdtempSync(join(tmpdir(), 'la-openspec-store-')));
  const bins = join(root, 'bin');
  mkdirSync(bins);
  for (const pkg of ['trmv', 'la']) {
    const dist = join(NODE_ROOT, pkg, 'dist', 'bin');
    expect(existsSync(dist), `${dist} is missing; run npm run build`).toBe(true);
    for (const file of readdirSync(dist)) symlinkSync(join(dist, file), join(bins, file.replace(/\.js$/, '')));
  }
  mkdirSync(join(root, 'home'));
  const identity = { NAME: 'Integration', EMAIL: 'integration@example.invalid' };
  env = {
    PATH: `${bins}${delimiter}${process.env.PATH ?? ''}`,
    HOME: join(root, 'home'),
    XDG_DATA_HOME: join(root, 'data'),
    OPENSPEC_TELEMETRY: '0',
    GIT_CONFIG_NOSYSTEM: '1',
    ...Object.fromEntries(
      ['AUTHOR', 'COMMITTER'].flatMap((role) => Object.entries(identity).map(([field, text]) => [`GIT_${role}_${field}`, text])),
    ),
  };
  repo = join(root, 'repo');
  mkdirSync(repo);
  writeFileSync(join(repo, 'README.md'), 'demo\n');
  for (const argv of [['init', '-q', '-b', 'main'], ['add', 'README.md'], ['commit', '-q', '-m', 'init']]) {
    const proc = run('git', ...argv);
    expect(proc.status, proc.stderr).toBe(0);
  }
  const file = 'living-architecture.yaml';
  mkdirSync(join(repo, '.git', 'living-architecture'));
  writeFileSync(join(repo, '.git', 'living-architecture', file), `format: ${currentFormat(file)}\ntracker: none\nopenspec: true\n`);
});

afterEach(() => rmSync(root, { recursive: true, force: true }));

describe('the private OpenSpec store with the real OpenSpec CLI', () => {
  it('is accepted by the CLI, and leaves the working tree alone', () => {
    const before = listing();
    const [id] = setUpStore();
    const doctor = run('la-doctor', '--require-config');
    expect(doctor.status, doctor.stdout + doctor.stderr).toBe(0);
    const listed = run('openspec', 'list', '--store', id);
    expect(listed.status, listed.stdout + listed.stderr).toBe(0);
    expect(listing()).toEqual(before);
    expect(run('git', 'status', '--porcelain', '--ignored').stdout).toBe('');
  });

  it('is reported once its folder is deleted', () => {
    const [, path] = setUpStore();
    rmSync(path, { recursive: true });
    const doctor = run('la-doctor', '--require-config');
    expect(doctor.status, doctor.stdout + doctor.stderr).toBe(1);
    expect(doctor.stdout).toContain('/la:openspec-init');
  });

  it('is refused by the CLI at the old location', () => {
    const old = join(repo, '.git', 'living-architecture', 'openspec');
    const proc = run('openspec', 'store', 'setup', value('openspec_store'), '--path', old, '--init-git');
    expect(proc.status, proc.stdout + proc.stderr).not.toBe(0);
  });
});
