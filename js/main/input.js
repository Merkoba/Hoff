// Setup mouse events
App.setup_mouse = () => {
  let add_button = DOM.el(`#add_button`)

  DOM.ev(add_button, `click`, () => {
    App.add_task()
  })

  DOM.ev(DOM.el(`#remove_button`), `click`, () => {
    App.remove_tasks_dialog()
  })

  DOM.ev(DOM.el(`#sort_button`), `click`, () => {
    App.sort_by_content()
  })

  DOM.ev(DOM.el(`#info_button`), `click`, () => {
    App.show_info()
  })

  let container = DOM.el(`#tasks`)

  DOM.ev(container, `click`, (e) => {
    let el = e.target.closest(`.task`)

    if (!el) {
      return
    }

    if (e.target.closest(`.task_remove`)) {
      App.remove_task(el)
      App.check_first()
    }
    else if (e.target.closest(`.task_bump`)) {
      App.bump_task(el)
    }
  })
}

// Setup keyboard and window events
App.setup_keyboard = () => {
  App.filter = App.create_debouncer(() => {
    App.do_filter()
  }, 120)

  App.on_input = App.create_debouncer((input) => {
    App.do_on_input(input)
  }, 400)

  let on_resize = App.create_debouncer(() => {
    App.resize_all_inputs()
  }, 120)

  DOM.ev(window, `resize`, () => {
    on_resize()
  })

  DOM.ev(window, `beforeunload`, () => {
    App.flush_active_input()
  })

  // Another tab saved its tasks: load them so this tab doesn't overwrite them
  DOM.ev(window, `storage`, (e) => {
    if ((e.key === App.ls_tasks) || (e.key === null)) {
      App.reload_tasks()
    }
  })

  let filter_el = DOM.el(`#filter`)

  DOM.ev(filter_el, `input`, () => {
    App.filter()
  })

  DOM.ev(document, `keydown`, (e) => {
    if (App.popup_open) {
      if (e.key === `Escape`) {
        App.hide_all_popups()
        e.preventDefault()
      }

      return
    }

    let has_modifier = e.ctrlKey || e.metaKey || e.altKey

    // Enter while an input method is composing text only confirms the text
    if (e.isComposing || (e.keyCode === 229)) {
      return
    }

    if (e.key === `Enter`) {
      if (App.filter_focused()) {
        App.focus_first()
        e.preventDefault()
      }
      else if (e.shiftKey && App.input_focused()) {
        // Allow Shift+Enter to insert a newline inside a task textarea
      }
      else if (!has_modifier) {
        App.add_task()
        e.preventDefault()
      }
    }
    else if (e.key === `Escape`) {
      if (App.filter_focused() || (filter_el.value !== ``)) {
        App.clear_filter()
        App.focus_first()
        e.preventDefault()
      }
    }
    else if (e.key === `ArrowUp`) {
      if (!App.input_focused() || App.is_cursor_on_edge_line(document.activeElement, `up`)) {
        App.move_input(`up`)
        e.preventDefault()
      }
    }
    else if (e.key === `ArrowDown`) {
      if (!App.input_focused() || App.is_cursor_on_edge_line(document.activeElement, `down`)) {
        App.move_input(`down`)
        e.preventDefault()
      }
    }
    else if (e.key === `Tab`) {
      if (e.shiftKey) {
        App.move_input(`up`)
      }
      else {
        App.move_input(`down`)
      }

      e.preventDefault()
    }
    else if (!has_modifier && (e.key.length === 1)) {
      let active = document.activeElement
      let on_check = active && active.classList && active.classList.contains(`task_check`)

      if (!on_check) {
        App.check_focus()
      }
    }
  })
}
