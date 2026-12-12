App.ls_tasks = `tasks_v2`
App.name = `Hoff`

// Program starts here
App.init = () => {
  App.first_check = true
  App.tasks = App.load_tasks()
  App.setup_backup()
  App.setup_mouse()
  App.setup_keyboard()
  App.setup_popups()
  App.show_tasks()
  App.start_update()
  App.update_title()
}

// Load and sanitize tasks from local storage
App.load_tasks = () => {
  let saved = App.get_local_storage(App.ls_tasks)

  if (!Array.isArray(saved)) {
    return []
  }

  let tasks = []
  let seen = new Set()

  for (let item of saved) {
    if (!item || (typeof item !== `object`)) {
      continue
    }

    let id = (typeof item.id === `string`) && item.id ? item.id : App.make_task_id()

    if (seen.has(id)) {
      id = App.make_task_id()
    }

    seen.add(id)
    let text = typeof item.text === `string` ? item.text : ``
    let date = Number.isFinite(item.date) ? item.date : Date.now()
    let done = Boolean(item.done)

    tasks.push({
      id,
      text,
      date,
      done,
    })
  }

  return tasks
}

// Create a unique task id
App.make_task_id = (date = Date.now()) => {
  return `${date}_${App.get_random_string(5)}`
}

// Return a clean serializable clone of a task list
App.clone_tasks = (tasks) => {
  return tasks.map(task => ({
    id: task.id,
    text: task.text,
    date: task.date,
    done: Boolean(task.done),
  }))
}

// Get visible task text inputs
App.get_visible_task_inputs = () => {
  return DOM.els(`.task:not(.hidden) .task_text`)
}

// Focus first visible input, or filter if none are visible
App.focus_first = () => {
  let inputs = App.get_visible_task_inputs()

  if (inputs[0]) {
    inputs[0].focus()
    return
  }

  let filter = DOM.el(`#filter`)

  if (filter) {
    filter.focus()
  }
}

// Put the tasks in the container
App.show_tasks = () => {
  let container = DOM.el(`#tasks`)
  container.innerHTML = ``

  for (let i = App.tasks.length - 1; i >= 0; i--) {
    let task = App.tasks[i]

    if (task) {
      let el = App.create_task_element(task)
      container.append(el)
      App.auto_resize(DOM.el(`.task_text`, el))
      App.check_important(task)
    }
  }

  App.do_filter()
  App.check_first()
}

// Create a task's element
App.create_task_element = (task) => {
  let el = DOM.create(`div`, `task`, `task_id_${task.id}`)

  if (task.done) {
    el.classList.add(`done`)
  }

  let top = DOM.create(`div`, `task_top`)
  let bottom = DOM.create(`div`, `task_bottom`)

  let info = DOM.create(`div`, `task_info`)
  App.set_info(info, task)
  top.append(info)
  el.append(top)

  let check = DOM.create(`input`, `task_check`)
  check.title = task.done ? `Mark as active` : `Mark as done`
  check.type = `checkbox`
  check.checked = Boolean(task.done)

  DOM.ev(check, `change`, () => {
    App.toggle_check(task, check.checked)
  })

  bottom.append(check)

  let text = DOM.create(`textarea`, `task_text`)
  text.value = task.text
  text.rows = 1
  text.spellcheck = false
  text.placeholder = `Write something here`

  DOM.ev(text, `blur`, () => {
    App.on_blur(text)
  })

  DOM.ev(text, `input`, () => {
    App.auto_resize(text)
    App.on_input(text)
  })

  bottom.append(text)
  App.scroll_to_top(text)
  let buttons = DOM.create(`div`, `task_buttons`)

  let remove = DOM.create(`div`, `task_remove task_button action`)
  remove.textContent = `×`
  remove.title = `Remove Task`
  buttons.append(remove)

  let bump = DOM.create(`div`, `task_bump task_button action`)
  bump.textContent = `↑`
  bump.title = `Bump Task`
  buttons.append(bump)

  bottom.append(buttons)
  el.append(bottom)
  el.dataset.id = task.id
  task.element = el
  return el
}

// Auto-resize a task textarea to fit its content
App.auto_resize = (text) => {
  if (!text) {
    return
  }

  text.style.height = `auto`

  if (text.scrollHeight > 0) {
    let border_height = text.offsetHeight - text.clientHeight
    text.style.height = `${text.scrollHeight + border_height}px`
  }
}

// Resize all visible task textareas (e.g. on viewport resize)
App.resize_all_inputs = () => {
  for (let text of App.get_visible_task_inputs()) {
    App.auto_resize(text)
  }
}

// Prepend a task in the container
App.prepend_task = (task) => {
  if (!task) {
    return
  }

  let container = DOM.el(`#tasks`)
  let el = App.create_task_element(task)
  container.prepend(el)
  App.auto_resize(DOM.el(`.task_text`, el))
  App.check_important(task)
  App.focus_input(el)
}

// Focus an element's input
App.focus_input = (el) => {
  let input = DOM.el(`.task_text`, el)

  if (input) {
    input.focus()
  }
}

// Flush pending unsaved changes in the currently focused textarea
App.flush_active_input = () => {
  let input = App.get_focused_input()

  if (input) {
    App.update_input(input, false)
  }
}

// Add a new task
App.add_task = (text = ``, date = Date.now()) => {
  App.flush_active_input()
  let id = App.make_task_id(date)

  let task = {
    id,
    text,
    date,
    done: false,
  }

  App.tasks.push(task)
  App.prepend_task(task)
  App.update_empty_filter()
  App.update_title()
  App.save_tasks()
}

// Get a task by id
App.get_task_by_id = (id) => {
  for (let task of App.tasks) {
    if (id === task.id) {
      return task
    }
  }
}

// Save tasks to local storage without DOM references
// Warn once if saving fails (private mode, full quota), since edits would be lost
App.save_tasks = () => {
  let ok = App.save_local_storage(App.ls_tasks, App.clone_tasks(App.tasks))

  if (!ok && !App.save_failed && !App.popup_open) {
    App.show_alert(`Tasks could not be saved.\nThe browser's storage may be full or disabled.`)
  }

  App.save_failed = !ok
}

// Reload tasks saved by another tab, keeping the focus and any unsaved edit
App.reload_tasks = () => {
  let input = App.get_focused_input()
  let filter_had_focus = App.filter_focused()
  let edit

  if (input) {
    let task_el = input.closest(`.task`)

    if (task_el) {
      edit = {
        id: task_el.dataset.id,
        value: input.value,
        start: input.selectionStart,
        end: input.selectionEnd,
      }
    }
  }

  App.tasks = App.load_tasks()
  App.show_tasks()
  App.update_title()

  if (filter_had_focus) {
    DOM.el(`#filter`).focus()
    return
  }

  if (!edit) {
    return
  }

  let task = App.get_task_by_id(edit.id)

  if (!task || !task.element) {
    return
  }

  let text = DOM.el(`.task_text`, task.element)

  // Keep what was being typed, on top of the reloaded text
  if (text.value !== edit.value) {
    text.value = edit.value
    App.auto_resize(text)
    App.update_input(text)
  }

  text.focus()
  text.setSelectionRange(edit.start, edit.end)
}

// Show remove tasks dialog
App.remove_tasks_dialog = () => {
  App.flush_active_input()
  let done_count = App.get_done_tasks().length
  let active_count = App.get_active_tasks().length
  let empty_count = App.get_empty_tasks().length
  let all_count = App.tasks.length

  let buttons = [
    [`Undo`, () => {
      App.undo_remove()
    }, true, !App.tasks_backup],
    [`Done (${done_count})`, () => {
      App.remove_done_tasks()
    }, false, done_count === 0],
    [`Active (${active_count})`, () => {
      App.remove_active_tasks()
    }, false, active_count === 0],
    [`Empty (${empty_count})`, () => {
      App.remove_empty_tasks()
    }, false, empty_count === 0],
    [`All (${all_count})`, () => {
      App.remove_all_tasks()
    }, false, all_count === 0],
  ]

  App.show_dialog(`Remove Tasks`, buttons)
}

// Remove tasks that are marked as done
App.remove_done_tasks = () => {
  let done = App.get_done_tasks()

  if (done.length > 0) {
    App.do_tasks_remove(done)
  }
}

// Remove tasks that are empty
App.remove_empty_tasks = () => {
  let empty = App.get_empty_tasks()

  if (empty.length > 0) {
    App.do_tasks_remove(empty)
  }
}

// Remove tasks that are active
App.remove_active_tasks = () => {
  let active = App.get_active_tasks()

  if (active.length > 0) {
    App.do_tasks_remove(active)
  }
}

// Remove all tasks
App.remove_all_tasks = () => {
  if (App.tasks.length > 0) {
    App.do_tasks_remove(App.tasks.slice(0))
  }
}

// Do task remove
App.do_tasks_remove = (tasks) => {
  App.backup_tasks()
  App.tasks = App.tasks.filter(x => !tasks.includes(x))
  App.save_tasks()
  App.show_tasks()
  App.update_title()
}

// Get a random int number from a range
App.get_random_int = (min, max, exclude = undefined) => {
  let num = Math.floor(Math.random() * (max - min + 1) + min)

  if ((exclude !== undefined) && (num === exclude)) {
    if (num + 1 <= max) {
      num = num + 1
    }
    else if (num - 1 >= min) {
      num = num - 1
    }
  }

  return num
}

// Get a random string of a certain length
App.get_random_string = (n) => {
  let text = ``
  let possible = `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789`

  for (let i = 0; i < n; i++) {
    text += possible[App.get_random_int(0, possible.length - 1)]
  }

  return text
}

// Remove a task
App.remove_task = (el) => {
  App.flush_active_input()
  App.backup_tasks()
  let id = el.dataset.id
  App.tasks = App.tasks.filter(x => x.id !== id)
  el.remove()
  App.update_empty_filter()
  App.update_title()
  App.save_tasks()
}

// Get tasks that are marked as done
App.get_done_tasks = () => {
  let done = []

  for (let task of App.tasks) {
    if (task.done) {
      done.push(task)
    }
  }

  return done
}

// Get tasks that are empty
App.get_empty_tasks = () => {
  let empty = []

  for (let task of App.tasks) {
    if (!task.text.trim()) {
      empty.push(task)
    }
  }

  return empty
}

// Get tasks that are active
App.get_active_tasks = () => {
  let active = []

  for (let task of App.tasks) {
    if (App.task_is_active(task)) {
      active.push(task)
    }
  }

  return active
}

// Check if a task is active
App.task_is_active = (task) => {
  return !task.done && Boolean(task.text.trim())
}

// Show some information
App.show_info = () => {
  let lines = [
    `${App.name} — Simple Offline TODO List`,
    ``,
    `• Tasks are saved locally in your browser (no network requests).`,
    `• End a task with "!" to highlight it as important.`,
    `• Hover a task's timestamp to see its exact date.`,
    `• Sort orders active tasks alphabetically (case insensitive).`,
    ``,
    `Shortcuts`,
    `• Enter — Add a new task`,
    `• Shift + Enter — Insert a new line`,
    `• ↑ / ↓ or Tab — Move between inputs`,
    `• Escape — Clear filter or close dialogs`,
  ]

  App.show_alert(lines.join(`\n`))
}

// Get input that is focused
App.get_focused_input = () => {
  let active = document.activeElement

  if (active && active.classList && active.classList.contains(`task_text`)) {
    return active
  }
}

// Check if no tasks - Focus first task
// If no task add one - Always at least 1 task
App.check_first = () => {
  if (App.tasks.length === 0) {
    if (App.first_check) {
      let now = Date.now()
      App.add_task(`You can also use the filter`, now - 4)
      App.add_task(`Meant for shortform keywords`, now - 3)
      App.add_task(`Add and remove tasks anytime`, now - 2)
      App.add_task(`Check the buttons above`, now - 1)
      App.add_task(`Welcome to ${App.name}`, now)
    }
    else {
      App.add_task()
    }
  }

  App.first_check = false
  App.focus_first()
}

// Check if cursor is on the top or bottom line of a textarea
App.is_cursor_on_edge_line = (textarea, direction) => {
  let style = window.getComputedStyle(textarea)
  let line_height = parseFloat(style.lineHeight) || 24
  let padding = (parseFloat(style.paddingTop) || 0) + (parseFloat(style.paddingBottom) || 0)
  let single_line = (textarea.scrollHeight - padding) <= (line_height * 1.5)

  if (single_line) {
    return true
  }

  let value = textarea.value
  let start = textarea.selectionStart
  let end = textarea.selectionEnd

  if (direction === `up`) {
    if (!value.includes(`\n`)) {
      return start === 0
    }

    return !value.slice(0, start).includes(`\n`)
  }

  if (!value.includes(`\n`)) {
    return end === value.length
  }

  return !value.slice(end).includes(`\n`)
}

// Move up or down to the next visible input
App.move_input = (direction) => {
  let items = [DOM.el(`#filter`)].concat(App.get_visible_task_inputs())
  let waypoint = false

  if (direction === `up`) {
    items.reverse()
  }

  for (let input of items) {
    if (waypoint) {
      input.focus()
      return
    }

    if (input === document.activeElement) {
      waypoint = true
    }
  }

  if (!waypoint && (items.length > 0)) {
    App.focus_first()
  }
}

// If no input focused then focus the first one
App.check_focus = () => {
  if (!App.input_focused() && !App.filter_focused()) {
    App.focus_first()
  }
}

// On input blur
App.on_blur = (el) => {
  App.update_input(el, true)
  App.auto_resize(el)
}

// On input event
App.do_on_input = (el) => {
  App.update_input(el)
}

// Update input
App.update_input = (el, reflect = false) => {
  let value = el.value.trim()

  if (reflect) {
    el.value = value
  }

  let task_el = el.closest(`.task`)

  if (!task_el) {
    return
  }

  let id = task_el.dataset.id
  let task = App.get_task_by_id(id)

  if (task && (task.text.trim() !== value)) {
    task.text = value
    App.update_date(task)
    App.update_title()
    let info = DOM.el(`.task_info`, task_el)
    App.set_info(info, task)
    App.check_important(task)
    App.save_tasks()
  }
}

// Check if a task input is focused
App.input_focused = () => {
  let active = document.activeElement
  return Boolean(active && active.classList && active.classList.contains(`task_text`))
}

// Check if filter is focused
App.filter_focused = () => {
  return document.activeElement === DOM.el(`#filter`)
}

// Update visibility of empty filter state message
App.update_empty_filter = () => {
  let empty_el = DOM.el(`#empty_filter`)

  if (!empty_el) {
    return
  }

  let filter_value = DOM.el(`#filter`).value.trim()
  let visible = App.get_visible_task_inputs().length

  if (filter_value && (visible === 0)) {
    empty_el.classList.remove(`hidden`)
  }
  else {
    empty_el.classList.add(`hidden`)
  }
}

// Filter tasks
App.do_filter = () => {
  let value = DOM.el(`#filter`).value.trim().toLowerCase()
  let words = value.split(/\s+/).filter(x => x !== ``)

  for (let task of App.tasks) {
    let el = task.element || DOM.el(`#task_id_${task.id}`)

    if (!el) {
      continue
    }

    let text = task.text.toLowerCase()
    let info = DOM.el(`.task_info`, el).textContent.toLowerCase()
    let match = words.every(x => text.includes(x) || info.includes(x))

    if (match) {
      el.classList.remove(`hidden`)
      App.auto_resize(DOM.el(`.task_text`, el))
    }
    else {
      el.classList.add(`hidden`)
    }
  }

  App.update_empty_filter()
}

// Clear the filter
App.clear_filter = () => {
  DOM.el(`#filter`).value = ``
  App.do_filter()
}

// Set a task's header info and exact-date hover tooltip
App.set_info = (el, task) => {
  if (!el) {
    return
  }

  if (task.text) {
    el.textContent = App.timeago(task.date)
    el.title = App.nice_date(task.date)
  }
  else {
    el.textContent = `Empty Task`
    el.title = ``
  }
}

// Toggle done checkbox
App.toggle_check = (task, done) => {
  if (!task) {
    return
  }

  let el = task.element || DOM.el(`#task_id_${task.id}`)

  if (el) {
    let text = DOM.el(`.task_text`, el)

    if (text) {
      App.update_input(text, true)
    }
  }

  task.done = Boolean(done)

  if (el) {
    el.classList.toggle(`done`, task.done)
    let check = DOM.el(`.task_check`, el)

    if (check) {
      check.title = task.done ? `Mark as active` : `Mark as done`
    }
  }

  App.update_date(task)
  App.check_important(task)
  App.update_title()
  App.move_to_top(task)
  App.sort_tasks()
  App.reorder_tasks()

  if (el) {
    App.set_info(DOM.el(`.task_info`, el), task)
  }

  App.save_tasks()
}

// Group tasks by done state, keeping the current order within each group
// The array order is the display order (reversed), so it must not be
// re-derived from dates, or edits and content sorting would get scrambled
App.sort_tasks = () => {
  App.tasks.sort((a, b) => Number(b.done) - Number(a.done))
}

// Move a task to the end of the array (the top of its section)
App.move_to_top = (task) => {
  let index = App.tasks.indexOf(task)

  if (index !== -1) {
    App.tasks.splice(index, 1)
    App.tasks.push(task)
  }
}

// Sort tasks that are not done by their text (case insensitive)
// Tasks that share a prefix like "todo: " end up grouped together
// Empty tasks stay at the top so a fresh task isn't buried
App.sort_by_content = () => {
  App.flush_active_input()

  let collator = new Intl.Collator(undefined, {
    sensitivity: `accent`,
    numeric: true,
  })

  let done = App.tasks.filter(x => x.done)
  let empty = App.tasks.filter(x => !x.done && !x.text.trim())
  let active = App.tasks.filter(x => App.task_is_active(x))

  // Array is displayed reversed, so sort descending to show A-Z top to bottom
  active.sort((a, b) => collator.compare(b.text.trim(), a.text.trim()))
  App.tasks = done.concat(active, empty)
  App.reorder_tasks()
  App.save_tasks()
}

// Reorder task elements to match App.tasks
App.reorder_tasks = () => {
  let fragment = document.createDocumentFragment()

  for (let task of App.tasks.slice(0).reverse()) {
    let el = task.element || DOM.el(`#task_id_${task.id}`)

    if (el) {
      fragment.appendChild(el)
    }
  }

  DOM.el(`#tasks`).appendChild(fragment)
}

// Setup backup debounce lock
App.setup_backup = () => {
  App.lock_backup = App.create_debouncer(() => {
    App.backup_locked = false
  }, 1234)
}

// Backup tasks as deep clones so Undo restores exact snapshot
App.backup_tasks = () => {
  if (App.backup_locked) {
    App.lock_backup()
    return
  }

  App.tasks_backup = App.clone_tasks(App.tasks)
  App.backup_locked = true
  App.lock_backup()
}

// Put back removed tasks, keeping anything added or edited since the removal
App.undo_remove = () => {
  if (App.tasks_backup) {
    App.tasks = App.restore_removed(App.tasks, App.tasks_backup)
    App.tasks_backup = undefined
    App.save_tasks()
    App.show_tasks()
    App.update_title()
  }
}

// Merge the backup's missing tasks back into the current list
// Each restored task goes after the task that preceded it in the backup
// Empty tasks created since (like the placeholder after removing all) are dropped
App.restore_removed = (current, backup) => {
  let current_ids = new Set(current.map(x => x.id))
  let backup_ids = new Set(backup.map(x => x.id))

  if (backup.every(x => current_ids.has(x.id))) {
    return current
  }

  let result = current.filter(x => backup_ids.has(x.id) || x.text.trim())

  for (let i = 0; i < backup.length; i++) {
    let task = backup[i]

    if (current_ids.has(task.id)) {
      continue
    }

    let index = 0

    // Find the nearest earlier backup task that is in the result
    for (let j = i - 1; j >= 0; j--) {
      let found = result.findIndex(x => x.id === backup[j].id)

      if (found !== -1) {
        index = found + 1
        break
      }
    }

    result.splice(index, 0, App.clone_tasks([task])[0])
  }

  // The array is displayed reversed, so done tasks come first
  result.sort((a, b) => Number(b.done) - Number(a.done))
  return result
}

// Check if a task is important (ends with "!" while active)
App.check_important = (task) => {
  let el = task.element || DOM.el(`#task_id_${task.id}`)

  if (!el) {
    return
  }

  let text = DOM.el(`.task_text`, el)

  if (!text) {
    return
  }

  let important = !task.done && text.value.trim().endsWith(`!`)

  if (important) {
    text.classList.add(`important`)
  }
  else {
    text.classList.remove(`important`)
  }
}

// Start the periodic timestamp update loop
App.start_update = () => {
  App.update()

  setInterval(() => {
    App.update()
  }, App.SECOND * 20)
}

// Refresh relative timestamps for all tasks
App.update = () => {
  for (let task of App.tasks) {
    let el = task.element || DOM.el(`#task_id_${task.id}`)

    if (el) {
      let info = DOM.el(`.task_info`, el)
      App.set_info(info, task)
    }
  }
}

// Update the document title with active task count
App.update_title = () => {
  let pending = App.tasks.filter(x => App.task_is_active(x)).length
  document.title = `${App.name} (${pending})`
}

// Update the date of a task
App.update_date = (task) => {
  task.date = Date.now()
  let el = task.element || DOM.el(`#task_id_${task.id}`)

  if (el) {
    let info = DOM.el(`.task_info`, el)

    if (info && task.text) {
      info.title = App.nice_date(task.date)
    }
  }
}

// Bump a task to the top of its section
App.bump_task = (el) => {
  App.flush_active_input()
  let id = el.dataset.id
  let task = App.get_task_by_id(id)

  if (!task) {
    return
  }

  App.update_date(task)
  App.move_to_top(task)
  App.sort_tasks()
  App.reorder_tasks()
  App.update()
  App.update_title()
  App.save_tasks()
}

// Scroll the textarea to the top
App.scroll_to_top = (text) => {
  text.selectionStart = 0
  text.selectionEnd = 0
  text.scrollTop = 0
}
