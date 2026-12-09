(function () {
  var STORAGE_KEY = "carreirahub:resume:v1";
  var MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

  function emptyResume() {
    return {
      template: "painel",
      personal: { name: "", title: "", email: "", phone: "", city: "", linkedin: "", website: "", photo: "" },
      summary: "",
      experiences: [],
      education: [],
      skills: [],
      skillGroups: [],
      languages: [],
      courses: [],
    };
  }

  var BLANK_ITEMS = {
    experiences: function () {
      return { role: "", company: "", city: "", start: "", end: "", current: false, description: "" };
    },
    education: function () {
      return { course: "", institution: "", start: "", end: "", status: "concluido" };
    },
    languages: function () {
      return { name: "", level: "intermediario" };
    },
    courses: function () {
      return { name: "", institution: "", year: "" };
    },
    skillGroups: function () {
      return { name: "", items: "" };
    },
  };

  function merge(base, saved) {
    var result = emptyResume();
    if (!saved || typeof saved !== "object") return result;
    Object.keys(result).forEach(function (key) {
      if (saved[key] === undefined) return;
      if (Array.isArray(result[key])) {
        result[key] = Array.isArray(saved[key]) ? saved[key] : [];
      } else if (typeof result[key] === "object") {
        result[key] = Object.assign({}, base[key], saved[key]);
      } else {
        result[key] = saved[key];
      }
    });
    return result;
  }

  function formatMonth(value) {
    if (!value) return "";
    var parts = String(value).split("-");
    if (parts.length < 2) return value;
    var month = parseInt(parts[1], 10);
    if (!month || month < 1 || month > 12) return value;
    return MONTHS[month - 1] + "/" + parts[0];
  }

  document.addEventListener("alpine:init", function () {
    window.Alpine.data("resumeBuilder", function () {
      return {
        data: emptyResume(),
        view: "edit",
        skillInput: "",
        savedAt: "",
        storageError: false,
        photoError: "",
        saveTimer: null,
        scale: 1,
        sheetHeight: 0,

        educationStatus: {
          concluido: "Concluído",
          cursando: "Cursando",
          trancado: "Trancado",
        },
        languageLevels: {
          basico: "Básico",
          intermediario: "Intermediário",
          avancado: "Avançado",
          fluente: "Fluente",
          nativo: "Nativo",
        },

        init: function () {
          try {
            var raw = window.localStorage.getItem(STORAGE_KEY);
            if (raw) this.data = merge(emptyResume(), JSON.parse(raw));
          } catch (error) {
            this.storageError = true;
          }
          this.$watch("data", this.scheduleSave.bind(this), { deep: true });
          this.$watch("view", this.fitSheet.bind(this));
          if (window.ResizeObserver && this.$refs.frame) {
            var observer = new ResizeObserver(this.fitSheet.bind(this));
            observer.observe(this.$refs.frame.parentElement);
            observer.observe(this.$refs.sheet);
          }
          this.$nextTick(this.fitSheet.bind(this));
        },

        fitSheet: function () {
          var frame = this.$refs.frame;
          var sheet = this.$refs.sheet;
          if (!frame || !sheet) return;
          var container = frame.parentElement;
          var style = window.getComputedStyle(container);
          var available =
            container.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
          if (available <= 0) return;
          this.scale = Math.min(1, available / sheet.offsetWidth);
          this.sheetHeight = sheet.offsetHeight;
        },

        get frameStyle() {
          if (!this.sheetHeight) return "";
          return "height:" + Math.ceil(this.sheetHeight * this.scale) + "px";
        },

        get sheetStyle() {
          return "transform:scale(" + this.scale + ");margin-left:" + (this.scale < 1 ? "0" : "auto");
        },

        scheduleSave: function () {
          var self = this;
          window.clearTimeout(this.saveTimer);
          this.saveTimer = window.setTimeout(function () {
            try {
              window.localStorage.setItem(STORAGE_KEY, JSON.stringify(self.data));
              var now = new Date();
              self.savedAt =
                String(now.getHours()).padStart(2, "0") + ":" + String(now.getMinutes()).padStart(2, "0");
              self.storageError = false;
            } catch (error) {
              self.storageError = true;
            }
          }, 400);
        },

        addItem: function (section) {
          this.data[section].push(BLANK_ITEMS[section]());
        },

        removeItem: function (section, index) {
          this.data[section].splice(index, 1);
        },

        moveItem: function (section, index, offset) {
          var target = index + offset;
          var list = this.data[section];
          if (target < 0 || target >= list.length) return;
          var item = list.splice(index, 1)[0];
          list.splice(target, 0, item);
        },

        addSkill: function () {
          var self = this;
          this.skillInput.split(",").forEach(function (raw) {
            var value = raw.trim().slice(0, 60);
            var exists = self.data.skills.some(function (skill) {
              return skill.toLowerCase() === value.toLowerCase();
            });
            if (value && !exists) self.data.skills.push(value);
          });
          this.skillInput = "";
        },

        removeSkill: function (index) {
          this.data.skills.splice(index, 1);
        },

        setPhoto: function (event) {
          var input = event.target;
          var file = input.files && input.files[0];
          input.value = "";
          if (!file) return;
          var allowed = ["image/jpeg", "image/png", "image/webp"];
          if (allowed.indexOf(file.type) === -1) {
            this.photoError = "Use uma imagem JPG, PNG ou WebP.";
            return;
          }
          if (file.size > 8 * 1024 * 1024) {
            this.photoError = "A imagem precisa ter no máximo 8 MB.";
            return;
          }
          var self = this;
          var reader = new FileReader();
          reader.onload = function () {
            var image = new Image();
            image.onload = function () {
              var maxEdge = 480;
              var scale = Math.min(1, maxEdge / Math.max(image.width, image.height));
              var canvas = document.createElement("canvas");
              canvas.width = Math.max(1, Math.round(image.width * scale));
              canvas.height = Math.max(1, Math.round(image.height * scale));
              canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
              self.data.personal.photo = canvas.toDataURL("image/jpeg", 0.85);
              self.photoError = "";
              self.$nextTick(self.fitSheet.bind(self));
            };
            image.onerror = function () {
              self.photoError = "Não foi possível ler essa imagem.";
            };
            image.src = reader.result;
          };
          reader.onerror = function () {
            self.photoError = "Não foi possível ler essa imagem.";
          };
          reader.readAsDataURL(file);
        },

        clearPhoto: function () {
          this.data.personal.photo = "";
          this.photoError = "";
          this.$nextTick(this.fitSheet.bind(this));
        },

        clearAll: function () {
          if (!window.confirm("Apagar todo o conteúdo do currículo neste navegador?")) return;
          this.data = emptyResume();
          this.photoError = "";
          try {
            window.localStorage.removeItem(STORAGE_KEY);
          } catch (error) {
            this.storageError = true;
          }
          this.savedAt = "";
        },

        exportPdf: function () {
          window.print();
        },

        period: function (start, end, current) {
          var from = formatMonth(start);
          var to = current ? "atual" : formatMonth(end);
          if (from && to) return from + " – " + to;
          return from || to;
        },

        blocks: function (text) {
          return String(text || "")
            .split("\n")
            .map(function (line) {
              var raw = line.trim();
              if (!raw) return null;
              if (raw.indexOf("## ") === 0) {
                var title = raw.slice(3).trim();
                return title ? { type: "heading", text: title } : null;
              }
              var bullet = raw.replace(/^[\s•\-*]+/, "").trim();
              return bullet ? { type: "bullet", text: bullet } : null;
            })
            .filter(Boolean);
        },

        contactRows: function () {
          var p = this.data.personal;
          return [
            { kind: "email", label: p.email },
            { kind: "phone", label: p.phone },
            { kind: "linkedin", label: p.linkedin },
            { kind: "web", label: p.website },
            { kind: "place", label: p.city },
          ].filter(function (row) {
            return row.label && String(row.label).trim();
          });
        },

        skillGroupsFilled: function () {
          return (this.data.skillGroups || [])
            .map(function (group) {
              var items = String(group.items || "")
                .split(/[\n,]/)
                .map(function (item) {
                  return item.trim();
                })
                .filter(Boolean);
              return { name: String(group.name || "").trim(), items: items };
            })
            .filter(function (group) {
              return group.name || group.items.length;
            });
        },

        hasSidebar: function () {
          var languages = this.data.languages.some(function (item) {
            return item.name && item.name.trim();
          });
          var courses = this.data.courses.some(function (item) {
            return item.name && item.name.trim();
          });
          return this.data.skills.length > 0 || this.skillGroupsFilled().length > 0 || languages || courses;
        },

        get progress() {
          var d = this.data;
          var checks = [
            d.personal.name,
            d.personal.title,
            d.personal.email || d.personal.phone,
            d.summary,
            d.experiences.length,
            d.education.length,
            d.skills.length || (d.skillGroups || []).some(function (group) {
              return (group.name && group.name.trim()) || (group.items && group.items.trim());
            }),
          ];
          var done = checks.filter(Boolean).length;
          return Math.round((done / checks.length) * 100);
        },

        get isEmpty() {
          var d = this.data;
          return (
            !d.personal.name &&
            !d.personal.title &&
            !d.personal.photo &&
            !d.summary &&
            !d.experiences.length &&
            !d.education.length &&
            !d.skills.length &&
            !this.skillGroupsFilled().length &&
            !d.languages.length &&
            !d.courses.length
          );
        },
      };
    });
  });
})();
