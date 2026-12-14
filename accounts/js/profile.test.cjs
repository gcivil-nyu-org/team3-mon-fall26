const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

// Just enough of the DOM for char-count.js and profile-photo.js.
class FakeElement {
  constructor(document, tag, attrs = {}) {
    this.ownerDocument = document;
    this.tagName = tag.toUpperCase();
    this.attrs = {...attrs};
    this.id = attrs.id || '';
    this.className = attrs.class || '';
    this.value = '';
    this.textContent = '';
    this.hidden = false;
    this.parent = null;
    this.children = [];
    this.listeners = {};
    this.classList = {
      contains: (name) => this.className.split(' ').includes(name),
      add: (name) => {
        if (!this.classList.contains(name)) this.className = `${this.className} ${name}`.trim();
      },
      remove: (name) => {
        this.className = this.className.split(' ').filter((part) => part !== name).join(' ');
      },
      toggle: (name, force) => (force ? this.classList.add(name) : this.classList.remove(name)),
    };
    document.all.push(this);
  }

  get maxLength() {
    return this.attrs.maxlength ? Number(this.attrs.maxlength) : -1;
  }

  getAttribute(name) {
    return name in this.attrs ? this.attrs[name] : null;
  }

  setAttribute(name, value) {
    this.attrs[name] = String(value);
  }

  append(...children) {
    children.forEach((child) => {
      child.parent = this;
      this.children.push(child);
    });
  }

  replaceChildren(...children) {
    this.children = [];
    this.append(...children);
  }

  after(element) {
    element.parent = this.parent;
    const siblings = this.parent.children;
    siblings.splice(siblings.indexOf(this) + 1, 0, element);
  }

  remove() {
    if (this.parent) this.parent.children.splice(this.parent.children.indexOf(this), 1);
    this.parent = null;
  }

  matches(selector) {
    if (selector.startsWith('.')) return this.classList.contains(selector.slice(1));
    if (selector.startsWith('[')) return selector.slice(1, -1) in this.attrs;
    return this.tagName === selector.toUpperCase();
  }

  closest(selector) {
    for (let node = this; node; node = node.parent) if (node.matches(selector)) return node;
    return null;
  }

  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }

  querySelectorAll(selector) {
    return this.children.flatMap((child) => [
      ...(child.matches(selector) ? [child] : []),
      ...child.querySelectorAll(selector),
    ]);
  }

  get childNodes() {
    return [...this.children];
  }

  cloneNode() {
    const copy = new FakeElement(this.ownerDocument, this.tagName, this.attrs);
    copy.className = this.className;
    copy.textContent = this.textContent;
    copy.append(...this.children.map((child) => child.cloneNode()));
    return copy;
  }

  addEventListener(type, handler) {
    this.listeners[type] = handler;
  }

  dispatch(type) {
    this.listeners[type]({});
  }

  focus() {}

  isAttached() {
    let node = this;
    while (node.parent) node = node.parent;
    return node === this.ownerDocument.body;
  }
}

function makeDocument() {
  const document = {all: []};
  document.body = new FakeElement(document, 'body');
  document.createElement = (tag) => new FakeElement(document, tag);
  document.getElementById = (id) => document.all.find((el) => el.id === id && el.isAttached()) || null;
  document.querySelectorAll = (selector) => {
    const attr = selector.match(/^\[(.+)\]$/)[1];
    return document.all.filter((el) => attr in el.attrs && el.isAttached());
  };
  return document;
}

function run(file, document, extra = {}) {
  vm.runInNewContext(fs.readFileSync(file, 'utf8'), {document, ...extra});
}

function bioField(document, value = '') {
  const field = new FakeElement(document, 'div', {class: 'field'});
  const wrap = new FakeElement(document, 'div', {class: 'input-wrap'});
  const textarea = new FakeElement(document, 'textarea', {id: 'id_bio', maxlength: '500', 'data-char-count': ''});
  textarea.value = value;
  wrap.append(textarea);
  field.append(wrap);
  document.body.append(field);
  return {field, wrap, textarea};
}

test('char count shows the length and limit under the field', () => {
  const document = makeDocument();
  const {field, wrap, textarea} = bioField(document, 'Pickup soccer');

  run('static/js/char-count.js', document);

  const counter = field.children[1];
  assert.equal(field.children[0], wrap);
  assert.equal(counter.textContent, '13 / 500');
  assert.equal(counter.className, 'field-help field-count');
  assert.equal(textarea.getAttribute('aria-describedby'), 'id_bio_count');
});

test('char count updates while typing and flags a full field', () => {
  const document = makeDocument();
  const {field, textarea} = bioField(document);
  run('static/js/char-count.js', document);

  textarea.value = 'x'.repeat(500);
  textarea.dispatch('input');

  const counter = field.children[1];
  assert.equal(counter.textContent, '500 / 500');
  assert.ok(counter.classList.contains('field-count--full'));
});

test('char count keeps an existing help text reference', () => {
  const document = makeDocument();
  const {textarea} = bioField(document);
  textarea.setAttribute('aria-describedby', 'id_bio_helptext');

  run('static/js/char-count.js', document);

  assert.equal(textarea.getAttribute('aria-describedby'), 'id_bio_helptext id_bio_count');
});

test('char count goes under the row when the box shares it with a button', () => {
  const document = makeDocument();
  const field = new FakeElement(document, 'div', {class: 'field'});
  const row = new FakeElement(document, 'div', {'data-char-count-anchor': ''});
  const wrap = new FakeElement(document, 'div', {class: 'input-wrap'});
  const input = new FakeElement(document, 'input', {id: 'id_custom_sport', maxlength: '50', 'data-char-count': ''});
  const button = new FakeElement(document, 'button');
  wrap.append(input);
  row.append(wrap, button);
  field.append(row);
  document.body.append(field);

  run('static/js/char-count.js', document);

  assert.deepEqual(row.children, [wrap, button]);
  assert.equal(field.children[1].textContent, '0 / 50');
});

function photoForm(document) {
  const field = new FakeElement(document, 'div', {class: 'profile-photo'});
  const preview = new FakeElement(document, 'div', {id: 'profile-photo-preview'});
  const input = new FakeElement(document, 'input', {id: 'id_avatar'});
  const button = new FakeElement(document, 'label', {id: 'profile-photo-button'});
  const removeButton = new FakeElement(document, 'button', {id: 'profile-photo-remove'});
  const removeInput = new FakeElement(document, 'input', {id: 'id_remove_avatar'});
  removeInput.value = 'False';
  button.textContent = 'Upload photo';
  preview.append(new FakeElement(document, 'span', {class: 'profile-photo-placeholder'}));
  field.append(preview, input, button, removeButton);
  document.body.append(field, removeInput);
  return {field, preview, input, button};
}

const URL = {createObjectURL: (file) => `blob:${file.name || 'photo'}`};

class DataTransfer {
  constructor() {
    this.files = [];
    this.items = {add: (file) => this.files.push(file)};
  }
}

function pick(input, file) {
  input.files = [file];
  input.value = `C:\\fakepath\\${file.name}`;
  input.dispatch('change');
}

test('a rejected photo puts the previous good pick back, so preview and upload match', () => {
  const document = makeDocument();
  const {preview, input, button} = photoForm(document);
  run('static/js/profile-photo.js', document, {URL, DataTransfer});
  const small = {name: 'small.png', size: 2 * 1024 * 1024};

  pick(input, small);
  pick(input, {name: 'big.png', size: 7.7 * 1024 * 1024});

  assert.deepEqual(input.files, [small]);
  assert.equal(preview.querySelector('img').src, 'blob:small.png');
  assert.equal(button.textContent, 'Change photo');
  assert.equal(document.getElementById('profile-photo-size-error').textContent, 'Choose a photo under 5 MB.');
});

test('without DataTransfer a rejected photo resets the preview to how the page loaded', () => {
  const document = makeDocument();
  const {preview, input, button} = photoForm(document);
  run('static/js/profile-photo.js', document, {URL});

  pick(input, {name: 'small.png', size: 2 * 1024 * 1024});
  pick(input, {name: 'big.png', size: 7.7 * 1024 * 1024});

  assert.equal(input.value, '');
  assert.equal(preview.querySelector('img'), null);
  assert.ok(preview.querySelector('.profile-photo-placeholder'));
  assert.equal(button.textContent, 'Upload photo');
  assert.equal(document.getElementById('id_remove_avatar').value, 'False');
});

test('a new pick replaces a photo error the server sent back', () => {
  const document = makeDocument();
  const {field, button, input} = photoForm(document);
  const serverError = new FakeElement(document, 'p', {class: 'field-error'});
  serverError.textContent = 'Choose a photo under 5 MB.';
  button.after(serverError);
  field.classList.add('field--error');
  run('static/js/profile-photo.js', document, {URL, DataTransfer});

  pick(input, {name: 'big.png', size: 8 * 1024 * 1024});
  assert.equal(field.querySelectorAll('.field-error').length, 1);

  pick(input, {name: 'small.png', size: 1024});
  assert.equal(field.querySelectorAll('.field-error').length, 0);
  assert.ok(!field.classList.contains('field--error'));
});

test('a photo over 5 MB is cleared with an error instead of being uploaded', () => {
  const document = makeDocument();
  const {field, preview, input, button} = photoForm(document);
  run('static/js/profile-photo.js', document, {URL});

  input.files = [{size: 7.7 * 1024 * 1024}];
  input.value = 'C:\\fakepath\\big.png';
  input.dispatch('change');

  assert.equal(input.value, '');
  assert.equal(document.getElementById('profile-photo-size-error').textContent, 'Choose a photo under 5 MB.');
  assert.equal(field.children[field.children.indexOf(button) + 1].id, 'profile-photo-size-error');
  assert.ok(field.classList.contains('field--error'));
  assert.equal(preview.querySelector('img'), null);
});

test('choosing a photo under 5 MB clears the size error and shows the preview', () => {
  const document = makeDocument();
  const {field, preview, input} = photoForm(document);
  run('static/js/profile-photo.js', document, {URL});

  input.files = [{size: 6 * 1024 * 1024}];
  input.dispatch('change');
  input.files = [{size: 2 * 1024 * 1024}];
  input.dispatch('change');

  assert.equal(document.getElementById('profile-photo-size-error'), null);
  assert.ok(!field.classList.contains('field--error'));
  assert.equal(preview.querySelector('img').src, 'blob:photo');
});
