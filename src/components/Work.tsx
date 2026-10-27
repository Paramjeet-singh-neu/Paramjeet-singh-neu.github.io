import "./styles/Work.css";
import { projects, emphasizeMetrics, type Project } from "../data/portfolioContent";

const featured = projects.filter((project) => project.featured);
const rest = projects.filter((project) => !project.featured);

const ProjectLinks = ({ links }: { links: Project["links"] }) => (
  <div className="project-links">
    {links.map((link) => (
      <a
        key={link.label}
        href={link.url}
        target="_blank"
        rel="noopener noreferrer"
        data-cursor="disable"
      >
        {link.label}
      </a>
    ))}
  </div>
);

const ProjectTech = ({ tech }: { tech: string[] }) => (
  <div className="project-tech">
    {tech.map((tag) => (
      <span key={tag}>{tag}</span>
    ))}
  </div>
);

const ProjectVisual = ({ project }: { project: Project }) => {
  if (project.image) {
    const href = project.links[0]?.url;
    const image = <img src={project.image} alt="" />;
    if (!href) return <div className="project-visual">{image}</div>;
    return (
      <a
        className="project-visual"
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        data-cursor="disable"
      >
        {image}
      </a>
    );
  }

  return (
    <div className="project-mark" aria-hidden="true">
      <span>{project.tech.slice(0, 2).join(" · ")}</span>
      <strong>{project.title}</strong>
    </div>
  );
};

const Work = () => {
  return (
    <div className="work-section" id="projects">
      <div className="work-container section-container">
        <h2>
          My <span>Work</span>
        </h2>
        <p className="work-lead">
          Public builds from{" "}
          <a
            href="https://github.com/Paramjeet-singh-neu"
            target="_blank"
            rel="noopener noreferrer"
            data-cursor="disable"
          >
            github.com/Paramjeet-singh-neu
          </a>
          . Each card links to the repo, and to a live demo when one is up.
        </p>

        <div className="project-featured">
          {featured.map((project) => (
            <article className="project-feature" key={project.title}>
              <div className="project-feature-copy">
                <p className="project-date">{project.date}</p>
                <h3>{project.title}</h3>
                {project.badge && <p className="project-badge">{project.badge}</p>}
                <p
                  className="project-summary"
                  dangerouslySetInnerHTML={{
                    __html: emphasizeMetrics(project.description),
                  }}
                />
                <p
                  className="project-details"
                  dangerouslySetInnerHTML={{
                    __html: emphasizeMetrics(project.details),
                  }}
                />
                <ProjectTech tech={project.tech} />
                <ProjectLinks links={project.links} />
              </div>
              <ProjectVisual project={project} />
            </article>
          ))}
        </div>

        <h3 className="project-more-heading">More on GitHub</h3>
        <div className="project-grid">
          {rest.map((project) => (
            <article className="project-card" key={project.title}>
              <ProjectVisual project={project} />
              <div className="project-card-copy">
                <p className="project-date">{project.date}</p>
                <h3>{project.title}</h3>
                {project.badge && <p className="project-badge">{project.badge}</p>}
                <p
                  className="project-summary"
                  dangerouslySetInnerHTML={{
                    __html: emphasizeMetrics(project.description),
                  }}
                />
                <p
                  className="project-details"
                  dangerouslySetInnerHTML={{
                    __html: emphasizeMetrics(project.details),
                  }}
                />
                <ProjectTech tech={project.tech} />
                <ProjectLinks links={project.links} />
              </div>
            </article>
          ))}
        </div>
      </div>
    </div>
  );
};

export default Work;
