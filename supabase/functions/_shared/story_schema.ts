// GENERATED from story.schema.json (the worker's export) by tools/gen_story_schema_ts.mjs. Do not edit; tests/connect-tools.test.mjs compares the two.
// A plain module, because the platform's bundler is not asked to understand JSON import attributes.
const schema: Record<string, unknown> = {
 "type": "object",
 "additionalProperties": false,
 "properties": {
  "schema": {
   "enum": [
    1
   ]
  },
  "brand": {
   "type": "object",
   "additionalProperties": false,
   "properties": {
    "channel": {
     "type": "string",
     "maxLength": 60,
     "pattern": "^(?!.*(?:https?:|www\\.|://|[\\\\]|\\.(?:download|digital|network|website|agency|casino|crypto|online|review|social|stream|studio|click|cloud|email|games|media|ninja|party|press|rocks|space|store|today|trade|video|world|asia|blog|chat|club|date|guru|host|info|life|link|live|loan|mobi|name|news|page|shop|site|tech|tips|tube|wang|work|zone|app|bet|bid|bio|biz|cam|com|dev|edu|eth|fun|gov|icu|ink|int|lol|men|mil|net|org|pro|tel|top|vip|win|wtf|xxx|xyz|ac|ai|am|ar|at|au|be|br|ca|cc|ch|cn|co|cz|de|dk|ee|es|eu|fi|fm|fr|gg|gl|gr|hk|id|ie|im|in|io|it|jp|ke|kr|ly|me|mx|ng|nl|no|nz|ph|pl|pt|ru|se|sg|sh|so|th|to|tv|tw|uk|us|vn|ws|za)\\b|(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9-]+\\.(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9-]+/)).*$"
    },
    "handle": {
     "type": "string",
     "maxLength": 31,
     "pattern": "^@[A-Za-z0-9._-]{3,30}$"
    },
    "credit_line": {
     "type": "string",
     "maxLength": 160,
     "pattern": "^(?!.*(?:https?:|www\\.|://|[\\\\]|\\.(?:download|digital|network|website|agency|casino|crypto|online|review|social|stream|studio|click|cloud|email|games|media|ninja|party|press|rocks|space|store|today|trade|video|world|asia|blog|chat|club|date|guru|host|info|life|link|live|loan|mobi|name|news|page|shop|site|tech|tips|tube|wang|work|zone|app|bet|bid|bio|biz|cam|com|dev|edu|eth|fun|gov|icu|ink|int|lol|men|mil|net|org|pro|tel|top|vip|win|wtf|xxx|xyz|ac|ai|am|ar|at|au|be|br|ca|cc|ch|cn|co|cz|de|dk|ee|es|eu|fi|fm|fr|gg|gl|gr|hk|id|ie|im|in|io|it|jp|ke|kr|ly|me|mx|ng|nl|no|nz|ph|pl|pt|ru|se|sg|sh|so|th|to|tv|tw|uk|us|vn|ws|za)\\b|(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9-]+\\.(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9-]+/)).*$"
    },
    "logo_asset": {
     "type": "string",
     "maxLength": 36,
     "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
    }
   },
   "required": []
  },
  "outro": {
   "type": "object",
   "additionalProperties": false,
   "properties": {
    "seconds": {
     "type": "number",
     "minimum": 5,
     "maximum": 20
    },
    "next_line": {
     "type": "string",
     "maxLength": 80,
     "pattern": "^(?!.*(?:https?:|www\\.|://|[\\\\]|\\.(?:download|digital|network|website|agency|casino|crypto|online|review|social|stream|studio|click|cloud|email|games|media|ninja|party|press|rocks|space|store|today|trade|video|world|asia|blog|chat|club|date|guru|host|info|life|link|live|loan|mobi|name|news|page|shop|site|tech|tips|tube|wang|work|zone|app|bet|bid|bio|biz|cam|com|dev|edu|eth|fun|gov|icu|ink|int|lol|men|mil|net|org|pro|tel|top|vip|win|wtf|xxx|xyz|ac|ai|am|ar|at|au|be|br|ca|cc|ch|cn|co|cz|de|dk|ee|es|eu|fi|fm|fr|gg|gl|gr|hk|id|ie|im|in|io|it|jp|ke|kr|ly|me|mx|ng|nl|no|nz|ph|pl|pt|ru|se|sg|sh|so|th|to|tv|tw|uk|us|vn|ws|za)\\b|(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9-]+\\.(?=[A-Za-z0-9-]*[A-Za-z])[A-Za-z0-9-]+/)).*$"
    }
   },
   "required": []
  },
  "name": {
   "type": "string",
   "maxLength": 64,
   "pattern": "^[A-Za-z0-9][A-Za-z0-9-]{0,63}$"
  },
  "engine": {
   "enum": [
    "sequence"
   ]
  },
  "notes": {
   "type": "string",
   "maxLength": 4000,
   "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
  },
  "sequence": {
   "type": "object",
   "additionalProperties": false,
   "properties": {
    "canvas": {
     "enum": [
      [
       1920,
       1080
      ],
      [
       1280,
       720
      ],
      [
       1080,
       1920
      ]
     ]
    },
    "fps": {
     "enum": [
      24,
      25,
      30
     ]
    },
    "theme": {
     "enum": [
      "light",
      "dark"
     ]
    },
    "hold_seconds": {
     "type": "number",
     "minimum": 0,
     "maximum": 10
    },
    "style_overrides": {
     "type": "object",
     "additionalProperties": false,
     "properties": {
      "choropleth": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "low": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "high": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "mode": {
         "enum": [
          "solid",
          "hatch"
         ]
        },
        "steps": {
         "anyOf": [
          {
           "enum": [
            "auto"
           ]
          },
          {
           "type": "integer",
           "minimum": 1,
           "maximum": 9
          }
         ]
        },
        "single_label": {
         "type": "string",
         "maxLength": 80,
         "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
        },
        "continuous": {
         "type": "boolean"
        },
        "cap": {
         "anyOf": [
          {
           "type": "boolean"
          },
          {
           "type": "number",
           "minimum": -1000000000,
           "maximum": 1000000000
          }
         ]
        },
        "diverging": {
         "anyOf": [
          {
           "enum": [
            false
           ]
          },
          {
           "type": "object",
           "additionalProperties": false,
           "properties": {
            "midpoint": {
             "type": "number",
             "minimum": -1000000000,
             "maximum": 1000000000
            },
            "mid": {
             "type": "string",
             "maxLength": 7,
             "pattern": "^#[0-9a-fA-F]{6}$"
            }
           },
           "required": [
            "midpoint"
           ]
          }
         ]
        }
       },
       "required": []
      },
      "dots": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "value": {
         "type": "integer",
         "minimum": 1,
         "maximum": 1000000
        },
        "baseline_value": {
         "type": "integer",
         "minimum": 1,
         "maximum": 1000000
        },
        "color": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "baseline_color": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "radius": {
         "type": "number",
         "minimum": 0.5,
         "maximum": 6
        },
        "min_spacing": {
         "type": "number",
         "minimum": 0,
         "maximum": 40
        },
        "placement_note": {
         "type": "string",
         "maxLength": 200,
         "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
        }
       },
       "required": []
      },
      "state": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "no_data_fill": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "outline_width": {
         "type": "number",
         "minimum": 0,
         "maximum": 4
        },
        "fill": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "metal_finish": {
         "type": "number",
         "minimum": 0,
         "maximum": 1
        },
        "metal_finish_style": {
         "enum": [
          "county"
         ]
        },
        "perimeter_glow": {
         "type": "number",
         "minimum": 0,
         "maximum": 1
        },
        "perimeter_glow_radius": {
         "type": "number",
         "minimum": 0,
         "maximum": 40
        },
        "perimeter_glow_colour": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        }
       },
       "required": []
      },
      "page": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "background": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        }
       },
       "required": []
      },
      "text": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "muted": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        }
       },
       "required": []
      },
      "network": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "color": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "width": {
         "type": "integer",
         "minimum": 1,
         "maximum": 12
        },
        "base_color": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "base_width": {
         "type": "integer",
         "minimum": 1,
         "maximum": 12
        },
        "base_alpha": {
         "type": "number",
         "minimum": 0,
         "maximum": 1
        },
        "base_dash": {
         "type": "array",
         "prefixItems": [
          {
           "type": "number",
           "minimum": 0.5,
           "maximum": 60
          },
          {
           "type": "number",
           "minimum": 0.5,
           "maximum": 60
          }
         ],
         "items": false,
         "minItems": 2,
         "maxItems": 2
        },
        "context_color": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "context_width": {
         "type": "number",
         "minimum": 0.1,
         "maximum": 8
        },
        "context_alpha": {
         "type": "number",
         "minimum": 0,
         "maximum": 1
        },
        "key_label": {
         "type": "string",
         "maxLength": 120,
         "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
        },
        "shields": {
         "anyOf": [
          {
           "type": "boolean"
          },
          {
           "type": "object",
           "additionalProperties": false,
           "properties": {
            "clearance_px": {
             "type": "number",
             "minimum": 1,
             "maximum": 500
            },
            "min_piece_px": {
             "type": "number",
             "minimum": 10,
             "maximum": 2000
            },
            "size_px": {
             "type": "number",
             "minimum": 10,
             "maximum": 200
            },
            "repeat_miles": {
             "type": "number",
             "minimum": 50,
             "maximum": 5000
            },
            "min_gap_px": {
             "type": "number",
             "minimum": 20,
             "maximum": 2000
            }
           },
           "required": []
          }
         ]
        }
       },
       "required": []
      },
      "layout": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "no_data_label": {
         "type": "string",
         "maxLength": 80,
         "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
        },
        "no_data_ambiguous_note": {
         "type": "string",
         "maxLength": 120,
         "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
        },
        "show_no_data_glyph": {
         "type": "boolean"
        }
       },
       "required": []
      },
      "hatch": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "bands": {
         "type": "integer",
         "minimum": 1,
         "maximum": 8
        },
        "breaks": {
         "type": "array",
         "items": {
          "type": "number",
          "minimum": -1000000000,
          "maximum": 1000000000
         },
         "minItems": 1,
         "maxItems": 8
        },
        "band_method": {
         "enum": [
          "quantile",
          "equal",
          "breaks"
         ]
        },
        "line_color": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        }
       },
       "required": []
      },
      "bars": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "axis": {
         "enum": [
          "fixed",
          "dynamic"
         ]
        },
        "measure": {
         "enum": [
          "rate",
          "count"
         ]
        },
        "top_n": {
         "type": "integer",
         "minimum": 1,
         "maximum": 20
        },
        "swap_seconds": {
         "type": "number",
         "minimum": 0,
         "maximum": 1.5
        },
        "label_width": {
         "type": "integer",
         "minimum": 60,
         "maximum": 600
        },
        "value_width": {
         "type": "integer",
         "minimum": 40,
         "maximum": 400
        }
       },
       "required": []
      },
      "districts": {
       "type": "object",
       "additionalProperties": false,
       "properties": {
        "line": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "ghost": {
         "type": "string",
         "maxLength": 7,
         "pattern": "^#[0-9a-fA-F]{6}$"
        },
        "width": {
         "type": "number",
         "minimum": 0,
         "maximum": 4
        },
        "opacity": {
         "type": "number",
         "minimum": 0,
         "maximum": 1
        },
        "ghost_opacity": {
         "type": "number",
         "minimum": 0,
         "maximum": 1
        },
        "dash_on": {
         "type": "integer",
         "minimum": 0,
         "maximum": 40
        },
        "dash_off": {
         "type": "integer",
         "minimum": 0,
         "maximum": 40
        }
       },
       "required": []
      }
     },
     "required": []
    },
    "clips": {
     "type": "array",
     "items": {
      "oneOf": [
       {
        "type": "object",
        "additionalProperties": false,
        "properties": {
         "kind": {
          "enum": [
           "title"
          ]
         },
         "id": {
          "type": "string",
          "maxLength": 40,
          "pattern": "^[a-z0-9][a-z0-9-]{0,39}$"
         },
         "seconds": {
          "type": "number",
          "minimum": 0.5,
          "maximum": 12
         },
         "headline": {
          "type": "string",
          "maxLength": 160,
          "pattern": "^[^\\u0000-\\u0009\\u000b-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
         },
         "subhead": {
          "type": "string",
          "maxLength": 320,
          "pattern": "^[^\\u0000-\\u0009\\u000b-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
         },
         "credit": {
          "type": "string",
          "maxLength": 160,
          "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
         },
         "align": {
          "enum": [
           "center",
           "left"
          ]
         },
         "fade": {
          "type": "number",
          "minimum": 0,
          "maximum": 2
         },
         "transition": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
           "kind": {
            "enum": [
             "cut",
             "crossfade",
             "fade"
            ]
           },
           "seconds": {
            "type": "number",
            "minimum": 0,
            "maximum": 3
           }
          },
          "required": [
           "kind"
          ]
         }
        },
        "required": [
         "kind",
         "seconds"
        ],
        "anyOf": [
         {
          "required": [
           "headline"
          ]
         },
         {
          "required": [
           "subhead"
          ]
         }
        ]
       },
       {
        "type": "object",
        "additionalProperties": false,
        "properties": {
         "kind": {
          "enum": [
           "render"
          ]
         },
         "id": {
          "type": "string",
          "maxLength": 40,
          "pattern": "^[a-z0-9][a-z0-9-]{0,39}$"
         },
         "dataset": {
          "type": "string",
          "maxLength": 64,
          "pattern": "^[a-z0-9_]{1,64}$"
         },
         "view": {
          "enum": [
           "map",
           "bars",
           "line",
           "paired",
           "panel",
           "shares",
           "globe"
          ]
         },
         "start": {
          "type": "string",
          "maxLength": 10,
          "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
         },
         "end": {
          "type": "string",
          "maxLength": 10,
          "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
         },
         "first_period": {
          "type": "string",
          "maxLength": 10,
          "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
         },
         "last_period": {
          "type": "string",
          "maxLength": 10,
          "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
         },
         "hold_seconds": {
          "type": "number",
          "minimum": 0,
          "maximum": 10
         },
         "subtitle": {
          "type": "string",
          "maxLength": 200,
          "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
         },
         "settings": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
           "measure": {
            "enum": [
             "rate",
             "count"
            ]
           },
           "top_n": {
            "type": "integer",
            "minimum": 1,
            "maximum": 20
           },
           "axis": {
            "enum": [
             "fixed",
             "dynamic"
            ]
           },
           "period_years": {
            "type": "integer",
            "minimum": 1,
            "maximum": 10
           },
           "period_align": {
            "enum": [
             "end",
             "start"
            ]
           },
           "line_axis_max": {
            "type": "number",
            "minimum": 0,
            "maximum": 1000000000
           },
           "line_top_n": {
            "type": "integer",
            "minimum": 1,
            "maximum": 20
           },
           "line_band": {
            "type": "object",
            "additionalProperties": false,
            "properties": {
             "first_period": {
              "type": "string",
              "maxLength": 10,
              "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
             },
             "last_period": {
              "type": "string",
              "maxLength": 10,
              "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
             },
             "low": {
              "type": "number",
              "minimum": -1000000000,
              "maximum": 1000000000
             },
             "high": {
              "type": "number",
              "minimum": -1000000000,
              "maximum": 1000000000
             },
             "label": {
              "type": "string",
              "maxLength": 120,
              "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
             }
            },
            "required": [
             "first_period",
             "last_period",
             "low",
             "high"
            ]
           },
           "keyframes_per_year": {
            "type": "integer",
            "minimum": 2,
            "maximum": 24
           },
           "declared_stills": {
            "type": "array",
            "items": {
             "type": "array",
             "prefixItems": [
              {
               "type": "string",
               "maxLength": 10,
               "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
              },
              {
               "type": "number",
               "minimum": 0.1,
               "maximum": 10
              },
              {
               "type": "string",
               "maxLength": 200,
               "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
              }
             ],
             "items": false,
             "minItems": 3,
             "maxItems": 3
            },
            "minItems": 1,
            "maxItems": 8
           },
           "callouts": {
            "type": "array",
            "items": {
             "type": "object",
             "additionalProperties": false,
             "properties": {
              "id": {
               "type": "string",
               "maxLength": 40,
               "pattern": "^[a-z0-9][a-z0-9-]{0,39}$"
              },
              "at": {
               "type": "string",
               "maxLength": 10,
               "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
              },
              "text": {
               "type": "string",
               "maxLength": 400,
               "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
              },
              "source": {
               "type": "object",
               "additionalProperties": false,
               "properties": {
                "name": {
                 "type": "string",
                 "maxLength": 120,
                 "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
                },
                "url": {
                 "type": "string",
                 "maxLength": 500,
                 "pattern": "^https?://[!-~]{3,490}$"
                }
               },
               "required": [
                "name",
                "url"
               ]
              },
              "entity": {
               "type": "string",
               "maxLength": 40,
               "pattern": "^[A-Za-z0-9][A-Za-z0-9_.+-]{0,39}$"
              },
              "seconds": {
               "type": "number",
               "minimum": 0.5,
               "maximum": 20
              },
              "position": {
               "enum": [
                "left-top",
                "centre-top",
                "right-top",
                "left-middle",
                "centre-middle",
                "right-middle",
                "left-bottom",
                "centre-bottom",
                "right-bottom"
               ]
              }
             },
             "required": [
              "at",
              "text",
              "source"
             ]
            },
            "minItems": 1,
            "maxItems": 12
           },
           "shares_scale": {
            "enum": [
             "share",
             "count"
            ]
           },
           "shares_decimals": {
            "type": "integer",
            "minimum": 0,
            "maximum": 3
           },
           "shares_order": {
            "type": "array",
            "items": {
             "type": "string",
             "maxLength": 40,
             "pattern": "^[A-Za-z0-9][A-Za-z0-9_.+-]{0,39}$"
            },
            "minItems": 1,
            "maxItems": 30
           },
           "shares_colors": {
            "type": "object",
            "propertyNames": {
             "pattern": "^[A-Za-z0-9][A-Za-z0-9_.+-]{0,39}$"
            },
            "additionalProperties": {
             "type": "string",
             "maxLength": 7,
             "pattern": "^#[0-9a-fA-F]{6}$"
            },
            "maxProperties": 30
           },
           "shares_groups": {
            "type": "object",
            "propertyNames": {
             "pattern": "^[A-Za-z0-9][A-Za-z0-9 _.,&()+'-]{0,39}$"
            },
            "additionalProperties": {
             "type": "array",
             "items": {
              "type": "string",
              "maxLength": 40,
              "pattern": "^[A-Za-z0-9][A-Za-z0-9_.+-]{0,39}$"
             },
             "minItems": 1,
             "maxItems": 30
            },
            "maxProperties": 12
           },
           "network_base_groups": {
            "type": "array",
            "items": {
             "enum": [
              "dated_pre1956",
              "dta_undated",
              "shp_pre1956",
              "shp_post1955",
              "shp_unknown",
              "shp_6b1"
             ]
            },
            "minItems": 1,
            "maxItems": 6
           },
           "network_base_label": {
            "type": "string",
            "maxLength": 120,
            "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
           },
           "network_readout_label": {
            "type": "string",
            "maxLength": 60,
            "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
           },
           "network_reveal": {
            "enum": [
             "milepost",
             "fade"
            ]
           },
           "network_context": {
            "type": "object",
            "additionalProperties": false,
            "properties": {
             "layer": {
              "enum": [
               "tiger_prisecroads",
               "ntad_nhpn"
              ]
             },
             "classes": {
              "type": "array",
              "items": {
               "enum": [
                "S1100",
                "S1200",
                "U",
                "S",
                "I"
               ]
              },
              "minItems": 1,
              "maxItems": 5
             },
             "at": {
              "type": "string",
              "maxLength": 10,
              "pattern": "^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$"
             },
             "fade_seconds": {
              "type": "number",
              "minimum": 0.1,
              "maximum": 10
             },
             "label": {
              "type": "string",
              "maxLength": 120,
              "pattern": "^[^\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]*$"
             },
             "credit": {
              "type": "string",
              "maxLength": 200,
              "pattern": "^(?:[^{}\\u0000-\\u001f\\u007f-\\u009f\\u00ad\\u200b-\\u200f\\u202a-\\u202e\\u2060-\\u206f\\ufeff\\ufff9-\\ufffb]|\\{year\\})*$"
             }
            },
            "required": [
             "layer",
             "at",
             "fade_seconds",
             "label"
            ]
           },
           "final_hold_seconds": {
            "type": "number",
            "minimum": 1.6,
            "maximum": 10
           },
           "extent": {
            "type": "object",
            "additionalProperties": false,
            "properties": {
             "state": {
              "type": "string",
              "maxLength": 2,
              "pattern": "^[A-Za-z]{2}$"
             }
            },
            "required": [
             "state"
            ]
           },
           "dot_value": {
            "type": "integer",
            "minimum": 1,
            "maximum": 1000000
           },
           "level": {
            "enum": [
             "state",
             "county",
             "city"
            ]
           },
           "state_insets": {
            "type": "boolean"
           }
          },
          "required": []
         },
         "transition": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
           "kind": {
            "enum": [
             "cut",
             "crossfade",
             "fade"
            ]
           },
           "seconds": {
            "type": "number",
            "minimum": 0,
            "maximum": 3
           }
          },
          "required": [
           "kind"
          ]
         },
         "forecast": {
          "type": "object",
          "additionalProperties": false,
          "properties": {
           "to": {
            "type": "integer",
            "minimum": 1000,
            "maximum": 9999
           },
           "method": {
            "enum": [
             "linear",
             "log",
             "moving_average"
            ]
           },
           "window": {
            "type": "integer",
            "minimum": 2,
            "maximum": 10
           },
           "across_breaks": {
            "type": "boolean"
           }
          },
          "required": [
           "to"
          ]
         }
        },
        "required": [
         "kind",
         "dataset",
         "view"
        ]
       }
      ]
     },
     "minItems": 1,
     "maxItems": 40
    }
   },
   "required": [
    "canvas",
    "fps",
    "theme",
    "clips"
   ]
  }
 },
 "required": [
  "schema",
  "name",
  "engine",
  "sequence"
 ],
 "$schema": "https://json-schema.org/draft/2020-12/schema",
 "$id": "ryagram-story-v1",
 "description": "Generated from ryagram/worker/schema.py by `python -m ryagram.worker.schema --write`; do not edit by hand. The worker re-validates every job; its check is authoritative.",
 "x-not-in-schema": [
  "the dataset allowlist and each dataset's offered views (the worker's config, not code)",
  "clip ids unique within a story",
  "start not after end, first_period not after last_period (same length)",
  "settings.line_band low not above high",
  "a title's headline or subhead not empty (the schema checks presence)",
  "network_base_groups needs a non-empty network_base_label; network_context.label, callout text and source names not empty",
  "callout ids unique within a clip",
  "what depends on the dataset or the run: a callout's period, entity, reading time and overlap; network_context.at; shares_order naming every band; the shares view only on a dataset with a composition",
  "free text: the worker tests Unicode categories (Cc, Cf, Cs, Co, Cn); the schema's pattern blocks the common ones only",
  "the story at most 256 KB, no duplicate keys, no NaN or Infinity",
  "brand and outro text: no link in any letter case (the pattern is case-sensitive), and brand.channel, brand.handle and brand.credit_line may not name the product (the 'Ryagram' rule, ryagram.profile.brand)",
  "the live look (the ENGINE checks these at render time, not the worker): choropleth.diverging needs choropleth.mode 'solid'; state.metal_finish_style 'county' needs choropleth low, high and diverging.mid"
 ]
};
export default schema;
