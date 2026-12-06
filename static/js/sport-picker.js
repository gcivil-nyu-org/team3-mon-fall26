(() => {
  const sportList = document.getElementById('profile-sport-list');
  const dropdown = document.getElementById('profile-sport-dropdown');
  const summary = document.getElementById('profile-sport-summary');
  const customInput = document.getElementById('id_custom_sport');
  const addButton = document.getElementById('add-custom-sport');

  if (!sportList || !dropdown || !summary || !customInput || !addButton) return;

  // "Skill level by sport": one row per checked sport, in the list's order.
  const skills = document.getElementById('profile-sport-skills');
  const skillList = document.getElementById('profile-sport-skill-list');
  const skillTemplate = document.getElementById('profile-sport-skill-template');
  // Levels of unticked sports, so ticking one again brings its level back.
  const savedLevels = new Map();
  let newRows = 0;

  const key = (sport) => sport.toLocaleLowerCase();

  const makeRow = (sport) => {
    const row = skillTemplate.content.firstElementChild.cloneNode(true);
    newRows += 1;
    const id = `sport-skill-new-${newRows}`;
    row.dataset.sport = sport;
    row.querySelector('input[name="sport_skill_name"]').value = sport;
    const label = row.querySelector('label');
    label.textContent = sport;
    label.htmlFor = id;
    const select = row.querySelector('select');
    select.id = id;
    select.value = savedLevels.get(key(sport)) || '';
    return row;
  };

  const syncSkills = () => {
    if (!skills || !skillList || !skillTemplate) return;
    const rows = new Map([...skillList.children].map((row) => [key(row.dataset.sport), row]));
    const checked = [...sportList.querySelectorAll('input[name="favorite_sports"]:checked')]
      .map((input) => input.value);
    const ordered = checked.map((sport) => rows.get(key(sport)) || makeRow(sport));
    rows.forEach((row, sportKey) => {
      if (!ordered.includes(row)) savedLevels.set(sportKey, row.querySelector('select').value);
    });
    skillList.replaceChildren(...ordered);
    skills.hidden = ordered.length === 0;
  };

  const updateSummary = () => {
    const selectedSports = [...sportList.querySelectorAll('input[name="favorite_sports"]:checked')]
      .map((input) => input.value);
    summary.textContent = selectedSports.length ? selectedSports.join(', ') : 'Choose sports';
    summary.title = selectedSports.join(', ');
  };

  document.addEventListener('pointerdown', (event) => {
    if (dropdown.open && !dropdown.contains(event.target)) dropdown.open = false;
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && dropdown.open) {
      dropdown.open = false;
      dropdown.querySelector('summary').focus();
    }
  });

  sportList.addEventListener('change', () => {
    updateSummary();
    syncSkills();
  });

  const addSport = () => {
    const name = customInput.value.trim();
    if (!name) {
      customInput.focus();
      return;
    }

    const existing = [...sportList.querySelectorAll('input[name="favorite_sports"]')]
      .find((input) => input.value.toLocaleLowerCase() === name.toLocaleLowerCase());

    if (existing) {
      existing.checked = true;
    } else {
      const label = document.createElement('label');
      label.className = 'profile-sport-option';
      label.dataset.sportOption = '';

      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.name = 'favorite_sports';
      checkbox.value = name;
      checkbox.checked = true;

      const text = document.createElement('span');
      text.textContent = name;

      label.append(checkbox, text);
      sportList.append(label);
    }

    customInput.value = '';
    customInput.focus();
    updateSummary();
    syncSkills();
  };

  updateSummary();
  syncSkills();
  addButton.addEventListener('click', addSport);
  customInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      addSport();
    }
  });
})();
