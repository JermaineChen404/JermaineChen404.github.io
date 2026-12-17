/* Chen Hejian — Academic Notebook
   Small progressive-enhancement script. No framework, no build, no tracking.
   The only source of course data is /data/courses.json. */

(function () {
  'use strict';

  var isZh = (document.documentElement.lang || '').toLowerCase().indexOf('zh') === 0;
  var page = document.body.getAttribute('data-page') || '';
  var missing = '<span class="course-empty">' + (isZh ? '暂无内容。' : 'Nothing here yet.') + '</span>';

  function pick(value) {
    if (value == null) return '';
    if (typeof value === 'string') return value;
    return (isZh ? value.zh : value.en) || '';
  }

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch];
    });
  }

  function pad(n) {
    return String(n).padStart(2, '0');
  }

  function unitsLabel(n) {
    return isZh ? n + ' 个单元' : n + ' ' + (Number(n) === 1 ? 'unit' : 'units');
  }

  function questionsLabel(n) {
    return isZh ? n + ' 道题' : n + ' ' + (Number(n) === 1 ? 'question' : 'questions');
  }

  function coursesLabel(n) {
    return isZh ? n + ' 门课程' : n + ' ' + (Number(n) === 1 ? 'course' : 'courses');
  }

  function workspacesLabel(n) {
    return isZh ? n + ' 套课程学习站' : n + ' course ' + (Number(n) === 1 ? 'workspace' : 'workspaces');
  }

  function termsLabel(n) {
    return isZh ? n + ' 个学期' : n + ' ' + (Number(n) === 1 ? 'term' : 'terms');
  }

  function numWordEn(n) {
    var words = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten'];
    return words[n] || String(n);
  }

  function courseHref(course) {
    return (isZh ? '/zh/course.html?id=' : '/course.html?id=') + encodeURIComponent(course.id);
  }

  function escapeAttr(value) {
    return esc(value).replace(/\n/g, ' ');
  }

  /* Language switch ------------------------------------------------------ */
  function updateLanguageLinks() {
    var path = window.location.pathname;
    var target;
    if (isZh) {
      target = path.replace(/^\/zh(?=\/|$)/, '') || '/';
      if (target.charAt(0) !== '/') target = '/' + target;
    } else {
      target = path === '/' ? '/zh/' : '/zh' + path;
    }
    target += window.location.search || '';
    document.querySelectorAll('[data-lang-switch]').forEach(function (link) {
      link.setAttribute('href', target);
    });
    document.querySelectorAll('[data-lang-switch]').forEach(function (link) {
      link.setAttribute('hreflang', isZh ? 'en' : 'zh-CN');
      link.setAttribute('lang', isZh ? 'en' : 'zh-CN');
    });
  }

  /* The Tableau workbook has a fixed 650px desktop canvas and a taller phone
     layout. Scale the desktop canvas up to fill the stage; use Tableau's own
     responsive layout at narrow widths. */
  function fitTableauFrames() {
    var stages = document.querySelectorAll('.live-stage');
    if (!stages.length) return;
    stages.forEach(function (stage) {
      var frame = stage.querySelector('iframe[data-tableau]');
      if (!frame) return;
      function resize() {
        var width = stage.clientWidth;
        if (!width) return;
        if (width > 650) {
          var scale = width / 650;
          frame.style.width = '650px';
          frame.style.height = '900px';
          frame.style.transform = 'scale(' + scale + ')';
          frame.style.transformOrigin = 'top left';
          stage.style.height = (900 * scale) + 'px';
        } else if (width >= 510) {
          frame.style.width = '100%';
          frame.style.height = '900px';
          frame.style.transform = 'none';
          stage.style.height = '900px';
        } else {
          frame.style.width = '100%';
          frame.style.height = '1180px';
          frame.style.transform = 'none';
          stage.style.height = '1180px';
        }
      }
      resize();
      if (typeof ResizeObserver !== 'undefined') {
        new ResizeObserver(resize).observe(stage);
      } else {
        window.addEventListener('resize', resize);
      }
    });
  }

  /* Masthead / issue chrome --------------------------------------------- */
  function applyChrome(data) {
    var semesters = Array.isArray(data.semesters) ? data.semesters : [];
    if (!semesters.length) return;
    var current = semesters[0];
    var term = pick(current.label);
    var issue = pad(semesters.length);
    var edition = isZh ? term + '版' : term + ' edition';

    document.querySelectorAll('[data-current-term]').forEach(function (node) { node.textContent = term; });
    document.querySelectorAll('[data-current-issue]').forEach(function (node) { node.textContent = issue; });
    document.querySelectorAll('[data-current-term-edition]').forEach(function (node) { node.textContent = edition; });

    var updated = document.querySelectorAll('[data-updated]');
    if (updated.length && data.updated) {
      var date = new Date(data.updated + 'T00:00:00Z');
      if (!isNaN(date.getTime())) {
        var formatted = new Intl.DateTimeFormat(isZh ? 'zh-CN' : 'en-GB', {
          month: 'long', year: 'numeric', timeZone: 'UTC'
        }).format(date);
        updated.forEach(function (node) { node.textContent = formatted; });
      }
    }
  }

  /* Home --------------------------------------------------------------- */
  function renderHome(data) {
    var semesters = Array.isArray(data.semesters) ? data.semesters : [];
    var current = semesters[0];
    if (!current) return;
    var courses = Array.isArray(current.courses) ? current.courses : [];
    var totalUnits = courses.reduce(function (sum, c) { return sum + (Number(c.units) || 0); }, 0);
    var totalQuestions = courses.reduce(function (sum, c) { return sum + (Number(c.questions) || 0); }, 0);

    var stats = {
      workspaces: courses.length,
      units: totalUnits,
      questions: totalQuestions
    };
    Object.keys(stats).forEach(function (key) {
      document.querySelectorAll('[data-stat="' + key + '"]').forEach(function (node) {
        node.textContent = stats[key];
      });
    });

    document.querySelectorAll('[data-index-count]').forEach(function (node) {
      node.textContent = isZh ? courses.length + ' 门课程' : numWordEn(courses.length) + ' courses';
    });

    var list = document.getElementById('home-course-list');
    if (!list) return;
    if (!courses.length) {
      list.innerHTML = '<li>' + missing + '</li>';
      return;
    }
    list.innerHTML = courses.map(function (course, index) {
      return '<li>' +
        '<a class="index-item" href="' + courseHref(course) + '">' +
          '<span class="item-top">' +
            '<span class="item-kicker">' + esc(course.code) + ' · ' + esc(pick(course.rubric)) + '</span>' +
            '<span class="item-num">' + pad(index + 1) + '</span>' +
          '</span>' +
          '<span class="item-title">' + esc(pick(course.title)) + '</span>' +
          '<span class="item-desc">' + esc(pick(course.summary)) + '</span>' +
          '<span class="item-meta">' +
            '<span>' + esc(unitsLabel(course.units)) + ' · ' + esc(questionsLabel(course.questions)) + '</span>' +
            '<span class="item-open">' + (isZh ? '查看课程' : 'View course') + ' <span class="arr" aria-hidden="true">↗</span></span>' +
          '</span>' +
        '</a>' +
      '</li>';
    }).join('');
  }

  /* Course library ----------------------------------------------------- */
  function courseCard(course, index, total) {
    var href = courseHref(course);
    var title = esc(pick(course.title));
    return '<article class="course-card">' +
      '<div class="course-card-top">' +
        '<p class="card-kicker">' + esc(course.code) + ' · ' + esc(pick(course.rubric)) + '</p>' +
        '<span class="card-num">' + pad(index + 1) + ' / ' + pad(total) + '</span>' +
      '</div>' +
      '<h3><a href="' + href + '">' + title + '</a></h3>' +
      '<p class="card-summary">' + esc(pick(course.summary)) + '</p>' +
      '<div class="card-stats"><span>' + esc(unitsLabel(course.units)) + '</span><span>' + esc(questionsLabel(course.questions)) + '</span></div>' +
      '<a class="card-link" href="' + href + '">' + (isZh ? '查看课程' : 'View course') + ' <span class="arr" aria-hidden="true">↗</span></a>' +
    '</article>';
  }

  function renderLibrary(data) {
    var semesters = Array.isArray(data.semesters) ? data.semesters : [];
    var root = document.getElementById('library-root');
    if (!root) return;

    var totalCourses = semesters.reduce(function (sum, s) { return sum + ((s.courses || []).length); }, 0);
    document.querySelectorAll('[data-library-terms]').forEach(function (node) { node.textContent = termsLabel(semesters.length); });
    document.querySelectorAll('[data-library-courses]').forEach(function (node) { node.textContent = workspacesLabel(totalCourses); });

    if (!semesters.length) {
      root.innerHTML = '<p class="course-empty">' + (isZh ? '还没有课程学习站。' : 'No course workspaces yet.') + '</p>';
      return;
    }

    root.innerHTML = semesters.map(function (sem, si) {
      var courses = Array.isArray(sem.courses) ? sem.courses : [];
      var heading = pick(sem.label);
      var kicker = [pick(sem.academicYear), pick(sem.term)].filter(Boolean).join(' · ');
      return '<article class="semester" id="' + escapeAttr(sem.id || ('term-' + si)) + '">' +
        '<header class="semester-head">' +
          '<div>' +
            '<p class="kicker">' + esc(kicker) + '</p>' +
            '<h2>' + esc(heading) + '</h2>' +
          '</div>' +
          '<p class="semester-summary">' + esc(pick(sem.summary)) + '</p>' +
        '</header>' +
        '<div class="course-grid">' + courses.map(function (c, i) { return courseCard(c, i, courses.length); }).join('') + '</div>' +
      '</article>';
    }).join('');
  }

  /* Course overview ---------------------------------------------------- */
  function renderCourse(data) {
    var root = document.getElementById('course-root');
    if (!root) return;
    var params = new URLSearchParams(window.location.search);
    var id = params.get('id');
    var semesters = Array.isArray(data.semesters) ? data.semesters : [];
    var semester = null;
    var course = null;
    var semIndex = -1;
    var courseIndex = -1;

    semesters.some(function (sem, si) {
      var list = Array.isArray(sem.courses) ? sem.courses : [];
      var ci = list.findIndex(function (c) { return c.id === id; });
      if (ci !== -1) { semester = sem; course = list[ci]; semIndex = si; courseIndex = ci; return true; }
      return false;
    });

    if (!course || !semester) {
      document.title = (isZh ? '未找到课程' : 'Course not found') + ' | Chen Hejian';
      root.innerHTML = '<div class="wrap"><section class="notfound">' +
        '<p class="kicker">' + (isZh ? '课程学习站' : 'Course workspaces') + '</p>' +
        '<h1>' + (isZh ? '没有找到这门课。' : 'Course not found.') + '</h1>' +
        '<p>' + (isZh ? '这个链接可能已经过时。请从课程汇总重新进入。' : 'This link may be out of date. Start again from the course library.') + '</p>' +
        '<a class="btn" href="' + (isZh ? '/zh/courses/' : '/courses/') + '">' + (isZh ? '返回课程汇总' : 'Back to course library') + ' <span class="go" aria-hidden="true">→</span></a>' +
      '</section></div>';
      return;
    }

    var title = pick(course.title);
    var semLabel = pick(semester.label);
    document.title = course.code + ' · ' + title + ' | Chen Hejian';
    var metaDesc = document.querySelector('meta[name="description"]');
    if (metaDesc) metaDesc.setAttribute('content', pick(course.summary));

    var courses = semester.courses || [];
    var previous = courseIndex > 0 ? courses[courseIndex - 1] : null;
    var next = courseIndex < courses.length - 1 ? courses[courseIndex + 1] : null;

    var facts = (course.facts || []).map(function (fact) {
      return '<div class="fact"><dt>' + esc(pick(fact.label)) + '</dt><dd>' + esc(pick(fact.value)) + '</dd></div>';
    }).join('');

    var topics = (course.topics || []).map(function (topic, i) {
      return '<li><span class="topic-num">' + pad(i + 1) + '</span><span>' + esc(pick(topic)) + '</span></li>';
    }).join('');

    var resources = (course.resources || []).map(function (resource) {
      return '<li>' + esc(pick(resource)) + '</li>';
    }).join('');

    var workspaceLink = course.workspace || '#';
    var openLabel = isZh ? '打开交互式学习站' : 'Open interactive workspace';
    var newTabLabel = isZh ? '（在新标签页打开）' : ' (opens in new tab)';
    var libraryHref = isZh ? '/zh/courses/' : '/courses/';

    var pager = '<nav class="course-pager" aria-label="' + (isZh ? '同本学期课程' : 'Courses in this term') + '">';
    if (previous) {
      pager += '<a href="' + courseHref(previous) + '"><span class="p-label">' + (isZh ? '上一门' : 'Previous course') + '</span><span class="p-title">' + esc(previous.code) + ' · ' + esc(pick(previous.title)) + '</span></a>';
    } else {
      pager += '<span class="pager-empty" aria-hidden="true"></span>';
    }
    if (next) {
      pager += '<a href="' + courseHref(next) + '"><span class="p-label">' + (isZh ? '下一门' : 'Next course') + '</span><span class="p-title">' + esc(next.code) + ' · ' + esc(pick(next.title)) + '</span></a>';
    } else {
      pager += '<span class="pager-empty" aria-hidden="true"></span>';
    }
    pager += '</nav>';

    root.innerHTML =
      '<div class="wrap">' +
        '<nav class="breadcrumb" aria-label="' + (isZh ? '面包屑导航' : 'Breadcrumb') + '">' +
          '<a href="' + libraryHref + '">' + (isZh ? '课程汇总' : 'Course workspaces') + '</a>' +
          '<span class="sep" aria-hidden="true">/</span>' +
          '<a href="' + libraryHref + '#' + escapeAttr(semester.id || '') + '">' + esc(semLabel) + '</a>' +
          '<span class="sep" aria-hidden="true">/</span>' +
          '<span aria-current="page">' + esc(course.code) + '</span>' +
        '</nav>' +
        '<header class="page-head course-page-head">' +
          '<div class="page-head-grid">' +
            '<div>' +
              '<p class="kicker">' + esc(semLabel) + ' · ' + (isZh ? '课程学习站' : 'Course workspace') + '</p>' +
              '<div class="course-code"><span>' + esc(course.code) + '</span><span aria-hidden="true">·</span><span>' + esc(pick(course.rubric)) + '</span></div>' +
              '<h1>' + esc(title) + '</h1>' +
              '<p class="course-summary">' + esc(pick(course.summary)) + '</p>' +
              '<div class="course-actions">' +
                '<a class="btn" href="' + escapeAttr(workspaceLink) + '" target="_blank" rel="noopener">' + openLabel + ' <span class="go" aria-hidden="true">↗</span><span class="sr-only">' + esc(newTabLabel) + '</span></a>' +
                '<a class="textlink" href="' + libraryHref + '">' + (isZh ? '全部课程汇总' : 'All course workspaces') + ' <span aria-hidden="true">←</span></a>' +
              '</div>' +
              '<p class="workspace-language-note"><span class="mark" aria-hidden="true"></span><span>' + (isZh ? '交互式学习站为 ' + esc(pick(course.workspaceLanguage)) + '，在新标签页打开。' : 'The interactive workspace is in ' + esc(pick(course.workspaceLanguage)) + ' and opens in a new tab.') + '</span></p>' +
            '</div>' +
            '<aside class="fact-panel" aria-label="' + (isZh ? '课程速览' : 'Course at a glance') + '">' +
              '<p class="fact-panel-label"><span>' + (isZh ? '课程速览' : 'At a glance') + '</span><span>' + esc(course.code) + '</span></p>' +
              '<dl class="fact-list">' + facts + '</dl>' +
            '</aside>' +
          '</div>' +
        '</header>' +
        '<div class="course-body">' +
          '<div class="course-layout">' +
            '<div class="course-main">' +
              '<section class="course-section" aria-labelledby="overview-heading">' +
                '<p class="kicker">' + (isZh ? '课程概览' : 'Overview') + '</p>' +
                '<h2 id="overview-heading">' + (isZh ? '这门课在做什么' : 'What this course is about') + '</h2>' +
                '<p class="overview-copy">' + esc(pick(course.overview)) + '</p>' +
              '</section>' +
              '<section class="course-section" aria-labelledby="topics-heading">' +
                '<p class="kicker">' + (isZh ? '覆盖范围' : 'Coverage') + '</p>' +
                '<h2 id="topics-heading">' + (isZh ? '学习站覆盖的内容' : 'What the workspace covers') + '</h2>' +
                '<ol class="topics-list">' + topics + '</ol>' +
              '</section>' +
              '<section class="course-section" aria-labelledby="sources-heading">' +
                '<p class="kicker">' + (isZh ? '资料与方法' : 'Sources &amp; method') + '</p>' +
                '<h2 id="sources-heading">' + (isZh ? '它从哪里来' : 'What it is built from') + '</h2>' +
                '<ul class="resource-list">' + resources + '</ul>' +
                (pick(course.note) ? '<div class="note"><p style="margin:0"><strong>' + (isZh ? '说明：' : 'Note:') + '</strong> ' + esc(pick(course.note)) + '</p></div>' : '') +
              '</section>' +
            '</div>' +
            '<aside class="course-aside" aria-label="' + (isZh ? '工作区信息' : 'Workspace details') + '">' +
              '<div class="aside-block">' +
                '<h2>' + (isZh ? '学习站信息' : 'Workspace details') + '</h2>' +
                '<dl class="aside-kv">' +
                  '<div><dt>' + (isZh ? '形式' : 'Format') + '</dt><dd>' + (isZh ? '交互式学习站' : 'Interactive study site') + '</dd></div>' +
                  '<div><dt>' + (isZh ? '正文语言' : 'Language') + '</dt><dd>' + esc(pick(course.workspaceLanguage)) + '</dd></div>' +
                  '<div><dt>' + (isZh ? '学期' : 'Edition') + '</dt><dd>' + esc(semLabel) + '</dd></div>' +
                  '<div><dt>' + (isZh ? '进度记录' : 'Progress') + '</dt><dd>' + (isZh ? '保存在本机浏览器' : 'Saved in this browser') + '</dd></div>' +
                  '<div><dt>' + (isZh ? '访问方式' : 'Access') + '</dt><dd>' + (isZh ? '免费，无需登录' : 'Free, no sign-in') + '</dd></div>' +
                '</dl>' +
              '</div>' +
              '<div class="aside-block">' +
                '<h2>' + (isZh ? '使用提示' : 'A note on use') + '</h2>' +
                '<p style="margin:0;font-size:11.5px;line-height:1.65;color:var(--muted)">' + (isZh ? '学习站是独立页面，会记录你在本机浏览器中的阅读和练习进度。回到本页可切换其他课程。' : 'The workspace is a standalone site. It keeps your reading and practice progress in this browser. Return to this page to switch courses.') + '</p>' +
              '</div>' +
            '</aside>' +
          '</div>' +
          pager +
        '</div>' +
      '</div>';
  }

  function showFatal(message) {
    var targets = document.querySelectorAll('[data-dynamic]');
    targets.forEach(function (target) {
      target.innerHTML = '<p class="library-error">' + esc(message) + '</p>';
    });
  }

  updateLanguageLinks();
  fitTableauFrames();

  var dataPromise = fetch('/data/courses.json', { cache: 'no-cache' }).then(function (response) {
    if (!response.ok) throw new Error('HTTP ' + response.status);
    return response.json();
  });

  dataPromise.then(function (data) {
    applyChrome(data);
    if (page === 'home') renderHome(data);
    if (page === 'courses') renderLibrary(data);
    if (page === 'course') renderCourse(data);
  }).catch(function (error) {
    console.error('Could not load the course catalogue:', error);
    if (page === 'course') {
      showFatal(isZh ? '暂时无法加载课程信息。请回到课程汇总重试。' : 'The course catalogue could not be loaded. Please return to the course library and try again.');
    }
  });
})();
