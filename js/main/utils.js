App.SECOND = 1000
App.MINUTE = 60 * App.SECOND
App.HOUR = 60 * App.MINUTE
App.DAY = 24 * App.HOUR
App.MONTH = 30 * App.DAY
App.YEAR = 365 * App.DAY

// Centralized function to create debouncers
App.create_debouncer = (func, delay) => {
  return (() => {
    let timer

    return (...args) => {
      clearTimeout(timer)

      timer = setTimeout(() => {
        func(...args)
      }, delay)
    }
  })()
}

// Get local storage object
App.get_local_storage = (ls_name) => {
  try {
    let raw = localStorage.getItem(ls_name)

    if (!raw) {
      return null
    }

    return JSON.parse(raw)
  }
  catch (err) {
    try {
      localStorage.removeItem(ls_name)
    }
    catch (remove_err) {
      return null
    }

    return null
  }
}

// Save local storage object, returns false on quota or access errors
App.save_local_storage = (ls_name, obj) => {
  try {
    localStorage.setItem(ls_name, JSON.stringify(obj))
    return true
  }
  catch (err) {
    return false
  }
}

// Get a nice date string
App.nice_date = (date = Date.now()) => {
  return dateFormat(date, `ddd - dd/mmm/yy - h:MM tt`)
}

// Print to the console
App.info = (s) => {
  // eslint-disable-next-line no-console
  console.info(s)
}

// Get a timeago string
App.timeago = (date) => {
  let diff = Math.max(0, Date.now() - date)

  if (diff < App.MINUTE) {
    return `Just Now`
  }

  let n = 0
  let m = [`minute`, `minutes`]

  if (diff < App.HOUR) {
    n = Math.round(diff / App.MINUTE)

    if (n >= 60) {
      n = 1
      m = [`hour`, `hours`]
    }
  }
  else if (diff < App.DAY) {
    n = App.round(diff / App.HOUR, 1)

    if (n >= 24) {
      n = 1
      m = [`day`, `days`]
    }
    else {
      m = [`hour`, `hours`]
    }
  }
  else if (diff < App.MONTH) {
    n = App.round(diff / App.DAY, 1)

    if (n >= 30) {
      n = 1
      m = [`month`, `months`]
    }
    else {
      m = [`day`, `days`]
    }
  }
  else if (diff < App.YEAR) {
    n = App.round(diff / App.MONTH, 1)

    if (n >= 12) {
      n = 1
      m = [`year`, `years`]
    }
    else {
      m = [`month`, `months`]
    }
  }
  else {
    n = App.round(diff / App.YEAR, 1)
    m = [`year`, `years`]
  }

  let w = App.plural(n, m[0], m[1])
  return `${n} ${w} ago`
}

App.round = (n, decimals) => {
  return Math.round(n * (10 ** decimals)) / (10 ** decimals)
}

App.plural = (n, singular, plural) => {
  if (n === 1) {
    return singular
  }

  return plural
}