// Load safety: a module whose top level runs no code that could read another module's binding.
import type * as TS from 'typescript';
import { ts } from './ts.js';

function isLiteral(node: TS.Node): boolean {
  const k = ts().SyntaxKind;
  return [k.StringLiteral, k.NumericLiteral, k.BigIntLiteral, k.NoSubstitutionTemplateLiteral, k.RegularExpressionLiteral, k.TrueKeyword, k.FalseKeyword, k.NullKeyword].includes(node.kind);
}

function hasModifier(node: TS.Node, kind: TS.SyntaxKind): boolean {
  return ts().canHaveModifiers(node) && (ts().getModifiers(node) ?? []).some((m) => m.kind === kind);
}

/** The names the module's own top-level declarations bind, imports excluded. */
function ownNames(file: TS.SourceFile): Set<string> {
  const out = new Set<string>();
  for (const statement of file.statements) {
    if (ts().isVariableStatement(statement)) {
      for (const d of statement.declarationList.declarations) if (ts().isIdentifier(d.name)) out.add(d.name.text);
    } else if (
      (ts().isFunctionDeclaration(statement) || ts().isClassDeclaration(statement) || ts().isEnumDeclaration(statement) || ts().isModuleDeclaration(statement)) &&
      statement.name !== undefined &&
      ts().isIdentifier(statement.name)
    ) {
      out.add(statement.name.text);
    }
  }
  return out;
}

class Classifier {
  constructor(private readonly own: Set<string>) {}

  private literalName(name: TS.PropertyName): boolean {
    return !ts().isComputedPropertyName(name) || ts().isStringLiteral(name.expression) || ts().isNumericLiteral(name.expression);
  }

  private inertName(name: TS.PropertyName | TS.BindingName | undefined): boolean {
    return name === undefined || !ts().isComputedPropertyName(name) || this.inert(name.expression);
  }

  private objectMember(member: TS.ObjectLiteralElementLike): boolean {
    if (ts().isSpreadAssignment(member)) return false;
    if (!this.literalName(member.name)) return false;
    if (ts().isPropertyAssignment(member)) return this.inert(member.initializer);
    if (ts().isShorthandPropertyAssignment(member)) return member.objectAssignmentInitializer === undefined && this.inert(member.name);
    return true;
  }

  /** A literal, function, load-safe class, literal-keyed object or array of inert parts, an assertion of one, or an
   * identifier the module's own top-level declarations bind. */
  inert(node: TS.Expression): boolean {
    const t = ts();
    if (isLiteral(node) || t.isFunctionExpression(node) || t.isArrowFunction(node)) return true;
    if (t.isPrefixUnaryExpression(node)) {
      return node.operator === t.SyntaxKind.MinusToken && (t.isNumericLiteral(node.operand) || t.isBigIntLiteral(node.operand));
    }
    if (t.isClassExpression(node)) return this.safeClass(node);
    if (t.isObjectLiteralExpression(node)) return node.properties.every((p) => this.objectMember(p));
    if (t.isArrayLiteralExpression(node)) return node.elements.every((e) => t.isOmittedExpression(e) || (!t.isSpreadElement(e) && this.inert(e)));
    if (t.isAsExpression(node) || t.isSatisfiesExpression(node) || t.isNonNullExpression(node) || t.isParenthesizedExpression(node) || t.isTypeAssertionExpression(node)) {
      return this.inert(node.expression);
    }
    return t.isIdentifier(node) && this.own.has(node.text);
  }

  private decorated(node: TS.Node): boolean {
    return ts().canHaveDecorators(node) && (ts().getDecorators(node) ?? []).length > 0;
  }

  private safeMember(member: TS.ClassElement): boolean {
    const t = ts();
    if (t.isClassStaticBlockDeclaration(member) || this.decorated(member)) return false;
    if (t.isFunctionLike(member) && member.parameters.some((p) => this.decorated(p))) return false;
    if (!this.inertName(member.name)) return false;
    const isStatic = hasModifier(member, t.SyntaxKind.StaticKeyword);
    return !(isStatic && t.isPropertyDeclaration(member) && member.initializer !== undefined && !this.inert(member.initializer));
  }

  /** No `extends`, no decorators, no static blocks; inert static initializers and computed member names. */
  safeClass(node: TS.ClassLikeDeclaration): boolean {
    const t = ts();
    if (this.decorated(node)) return false;
    if ((node.heritageClauses ?? []).some((h) => h.token === t.SyntaxKind.ExtendsKeyword)) return false;
    return node.members.every((m) => this.safeMember(m));
  }

  private valueFreeNamespace(node: TS.ModuleDeclaration): boolean {
    const t = ts();
    const body = node.body;
    if (body === undefined) return true;
    if (t.isModuleDeclaration(body)) return this.valueFreeNamespace(body);
    if (!t.isModuleBlock(body)) return false;
    return body.statements.every(
      (s) => t.isTypeAliasDeclaration(s) || t.isInterfaceDeclaration(s) || hasModifier(s, t.SyntaxKind.DeclareKeyword) || (t.isModuleDeclaration(s) && this.valueFreeNamespace(s)),
    );
  }

  private safeEnum(node: TS.EnumDeclaration): boolean {
    const t = ts();
    return node.members.every((m) => {
      const value = m.initializer;
      if (value === undefined || t.isStringLiteral(value) || t.isNumericLiteral(value)) return true;
      return t.isPrefixUnaryExpression(value) && value.operator === t.SyntaxKind.MinusToken && t.isNumericLiteral(value.operand);
    });
  }

  safe(statement: TS.Statement): boolean {
    const t = ts();
    if (t.isImportDeclaration(statement) || t.isExportDeclaration(statement)) return true;
    if (t.isImportEqualsDeclaration(statement)) return statement.isTypeOnly || t.isExternalModuleReference(statement.moduleReference);
    if (t.isTypeAliasDeclaration(statement) || t.isInterfaceDeclaration(statement) || t.isFunctionDeclaration(statement)) return true;
    if (hasModifier(statement, t.SyntaxKind.DeclareKeyword)) return true;
    if (t.isModuleDeclaration(statement)) return this.valueFreeNamespace(statement);
    if (t.isEnumDeclaration(statement)) return this.safeEnum(statement);
    if (t.isClassDeclaration(statement)) return this.safeClass(statement);
    if (t.isVariableStatement(statement)) {
      return statement.declarationList.declarations.every((d) => t.isIdentifier(d.name) && (d.initializer === undefined || this.inert(d.initializer)));
    }
    if (t.isExportAssignment(statement)) return this.inert(statement.expression);
    return t.isExpressionStatement(statement) && t.isStringLiteral(statement.expression) && statement.expression.text === 'use strict';
  }
}

/** The first top-level statement of `file` that is not load-safe; undefined when the module is load-safe. */
export function firstUnsafeStatement(file: TS.SourceFile): TS.Statement | undefined {
  const classifier = new Classifier(ownNames(file));
  return file.statements.find((s) => !classifier.safe(s));
}
