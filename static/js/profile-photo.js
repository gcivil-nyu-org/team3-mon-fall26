(() => {
  const input = document.getElementById('id_avatar');
  const preview = document.getElementById('profile-photo-preview');
  const button = document.getElementById('profile-photo-button');
  const removeButton = document.getElementById('profile-photo-remove');
  const removeInput = document.getElementById('id_remove_avatar');

  if (!input || !preview || !button || !removeButton || !removeInput) return;

  // Same limit as AVATAR_MAX_BYTES in accounts/forms.py.
  const MAX_BYTES = 5 * 1024 * 1024;
  const photoField = input.closest('.profile-photo');

  // The photo the form will upload, so a rejected pick can put it back.
  let acceptedFile = null;
  // How the photo looked when the page loaded, for browsers that can't put a file back.
  const loaded = {
    preview: [...preview.childNodes].map((node) => node.cloneNode(true)),
    buttonText: button.textContent,
    removeHidden: removeButton.hidden,
    removeValue: removeInput.value,
  };

  // Replaces any photo error on the page, including one the server sent back with the form, so a
  // new pick never shows a stale or doubled message. An empty message just clears it.
  const showPhotoError = (message) => {
    if (photoField) photoField.querySelectorAll('.field-error').forEach((error) => error.remove());
    if (photoField) photoField.classList.toggle('field--error', Boolean(message));
    if (!message) return;
    const error = document.createElement('p');
    error.className = 'field-error';
    error.id = 'profile-photo-size-error';
    error.textContent = message;
    button.after(error);
  };

  // Puts the previous good photo back in the input so the preview and the upload still match.
  const restoreAcceptedFile = () => {
    if (!acceptedFile) {
      input.value = '';
      return;
    }
    try {
      const transfer = new DataTransfer();
      transfer.items.add(acceptedFile);
      input.files = transfer.files;
    } catch (error) {
      // No way to set input.files here: drop the pick and show the photo as it was on load.
      input.value = '';
      acceptedFile = null;
      preview.replaceChildren(...loaded.preview.map((node) => node.cloneNode(true)));
      button.textContent = loaded.buttonText;
      removeButton.hidden = loaded.removeHidden;
      removeInput.value = loaded.removeValue;
    }
  };

  const showPlaceholder = () => {
    const placeholder = document.createElement('span');
    placeholder.className = 'profile-photo-placeholder';
    placeholder.setAttribute('aria-hidden', 'true');
    preview.replaceChildren(placeholder);
    button.textContent = 'Upload photo';
    removeButton.hidden = true;
  };

  input.addEventListener('change', () => {
    const [file] = input.files;
    if (!file) return;
    // A big photo is caught here, before upload, so the rest of the form isn't lost to the
    // server's request size limit (#156).
    if (file.size > MAX_BYTES) {
      restoreAcceptedFile();
      showPhotoError('Choose a photo under 5 MB.');
      return;
    }
    acceptedFile = file;
    showPhotoError('');

    let image = preview.querySelector('img');
    if (!image) {
      image = document.createElement('img');
      preview.replaceChildren(image);
    }
    image.alt = 'Your new profile photo';
    image.src = URL.createObjectURL(file);
    button.textContent = 'Change photo';
    removeButton.hidden = false;
    removeInput.value = 'False';
  });

  // The photo is removed when the form is saved.
  removeButton.addEventListener('click', () => {
    input.value = '';
    acceptedFile = null;
    removeInput.value = 'True';
    showPhotoError('');
    showPlaceholder();
    button.focus();
  });

  // Keep the photo cleared if the form comes back with errors after clicking the X.
  if (removeInput.value === 'True') showPlaceholder();
})();
